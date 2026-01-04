/**
 * Medical Knowledge Graph Worker
 * 
 * BullMQ worker for background PubMed ingestion with:
 * - Concurrency limiting (5 workers max)
 * - Exponential backoff retry
 * - Dead letter queue for failures
 * - Progress events via Redis pub/sub
 */

import 'dotenv/config';
import { Worker, Queue, Job, QueueEvents } from 'bullmq';
import IORedis from 'ioredis';
import neo4j, { Driver } from 'neo4j-driver';

// Configuration from environment
const config = {
    redis: {
        host: process.env.REDIS_HOST || 'localhost',
        port: parseInt(process.env.REDIS_PORT || '6379'),
        maxRetriesPerRequest: null,
    },
    neo4j: {
        uri: process.env.NEO4J_URI || 'bolt://localhost:7687',
        user: process.env.NEO4J_USER || 'neo4j',
        password: process.env.NEO4J_PASSWORD || 'medgraph_dev_2024',
    },
    worker: {
        concurrency: parseInt(process.env.WORKER_CONCURRENCY || '5'),
        maxRetries: parseInt(process.env.WORKER_MAX_RETRIES || '3'),
        retryDelayMs: parseInt(process.env.WORKER_RETRY_DELAY_MS || '1000'),
        batchSize: parseInt(process.env.NEO4J_BATCH_SIZE || '1000'),
    },
};

// Redis connection
const redis = new IORedis(config.redis);

// Neo4j driver
let neo4jDriver: Driver;

/**
 * Initialize Neo4j connection
 */
async function initNeo4j(): Promise<void> {
    neo4jDriver = neo4j.driver(
        config.neo4j.uri,
        neo4j.auth.basic(config.neo4j.user, config.neo4j.password),
        { maxConnectionPoolSize: 50 }
    );

    await neo4jDriver.verifyConnectivity();
    console.log('✅ Neo4j connected');
}

/**
 * Ingestion job data interface
 */
interface IngestionJobData {
    pmids: string[];
    force?: boolean;
    callbackUrl?: string;
}

/**
 * Progress update interface
 */
interface ProgressUpdate {
    completed: number;
    total: number;
    currentPmid?: string;
    message: string;
}

/**
 * Create the ingestion queue
 */
const ingestionQueue = new Queue<IngestionJobData>('ingestion', {
    connection: redis,
    defaultJobOptions: {
        attempts: config.worker.maxRetries,
        backoff: {
            type: 'exponential',
            delay: config.worker.retryDelayMs,
        },
        removeOnComplete: {
            count: 1000, // Keep last 1000 completed jobs
        },
        removeOnFail: {
            count: 5000, // Keep last 5000 failed jobs for debugging
        },
    },
});

/**
 * Queue events for monitoring
 */
const queueEvents = new QueueEvents('ingestion', { connection: redis });

queueEvents.on('completed', ({ jobId }) => {
    console.log(`✅ Job ${jobId} completed`);
});

queueEvents.on('failed', ({ jobId, failedReason }) => {
    console.error(`❌ Job ${jobId} failed: ${failedReason}`);
});

queueEvents.on('progress', ({ jobId, data }) => {
    const progress = data as ProgressUpdate;
    console.log(`📊 Job ${jobId}: ${progress.completed}/${progress.total} - ${progress.message}`);
});

/**
 * Process a single PMID
 */
async function processPmid(
    pmid: string,
    job: Job<IngestionJobData>
): Promise<boolean> {
    try {
        // In a real implementation, this would:
        // 1. Fetch abstract from PubMed
        // 2. Extract entities via Claude NER
        // 3. Extract relationships
        // 4. Write to Neo4j

        console.log(`Processing PMID: ${pmid}`);

        // Simulate processing time
        await new Promise((resolve) => setTimeout(resolve, 100));

        return true;
    } catch (error) {
        console.error(`Failed to process PMID ${pmid}:`, error);
        return false;
    }
}

/**
 * Main worker processor
 */
async function processIngestionJob(
    job: Job<IngestionJobData>
): Promise<void> {
    const { pmids, force = false, callbackUrl } = job.data;

    console.log(`🚀 Starting ingestion job ${job.id} with ${pmids.length} PMIDs`);

    let completed = 0;
    let failed = 0;

    // Process PMIDs in batches
    const batchSize = 10; // Process 10 at a time within concurrency limit

    for (let i = 0; i < pmids.length; i += batchSize) {
        const batch = pmids.slice(i, i + batchSize);

        const results = await Promise.all(
            batch.map((pmid) => processPmid(pmid, job))
        );

        // Count successes and failures
        results.forEach((success) => {
            if (success) {
                completed++;
            } else {
                failed++;
            }
        });

        // Update progress
        await job.updateProgress({
            completed,
            total: pmids.length,
            currentPmid: batch[batch.length - 1],
            message: `Processed ${completed + failed}/${pmids.length} papers`,
        } as ProgressUpdate);

        // Publish progress event
        await redis.publish(
            `ingestion:${job.id}:progress`,
            JSON.stringify({
                jobId: job.id,
                completed,
                failed,
                total: pmids.length,
                percentage: ((completed + failed) / pmids.length) * 100,
            })
        );
    }

    console.log(`✅ Job ${job.id} completed: ${completed} succeeded, ${failed} failed`);

    // Send callback if configured
    if (callbackUrl) {
        try {
            await fetch(callbackUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    jobId: job.id,
                    status: failed > 0 ? 'partial' : 'completed',
                    completed,
                    failed,
                    total: pmids.length,
                }),
            });
        } catch (error) {
            console.error('Callback failed:', error);
        }
    }
}

/**
 * Create and start the worker
 */
async function startWorker(): Promise<void> {
    console.log('🔧 Starting Medical Knowledge Graph Worker...');

    // Initialize Neo4j
    await initNeo4j();

    // Create worker with concurrency limit
    const worker = new Worker<IngestionJobData>(
        'ingestion',
        processIngestionJob,
        {
            connection: redis,
            concurrency: config.worker.concurrency,
            limiter: {
                max: config.worker.concurrency,
                duration: 1000, // Per second
            },
        }
    );

    worker.on('ready', () => {
        console.log(`✅ Worker ready with concurrency: ${config.worker.concurrency}`);
    });

    worker.on('error', (error) => {
        console.error('Worker error:', error);
    });

    // Graceful shutdown
    const shutdown = async (signal: string): Promise<void> => {
        console.log(`\n${signal} received. Shutting down gracefully...`);

        await worker.close();
        await ingestionQueue.close();
        await queueEvents.close();
        await neo4jDriver.close();
        await redis.quit();

        console.log('👋 Worker shutdown complete');
        process.exit(0);
    };

    process.on('SIGTERM', () => shutdown('SIGTERM'));
    process.on('SIGINT', () => shutdown('SIGINT'));

    console.log('🎯 Worker running. Waiting for jobs...');
}

// Start the worker
startWorker().catch((error) => {
    console.error('Failed to start worker:', error);
    process.exit(1);
});
