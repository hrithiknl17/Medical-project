/**
 * Medical Knowledge Graph - API Type Definitions
 * 
 * These types define the request/response contracts for the REST API
 * and GraphQL subscriptions. They are shared between frontend and backend.
 */

import type {
    Citation,
    Entity,
    EntityType,
    GraphExport,
    JobId,
    Paper,
    PMID,
    Relationship,
    RelationType,
    UserId,
} from './entities';

// =============================================================================
// Common Types
// =============================================================================

/**
 * Pagination parameters for cursor-based pagination
 */
export interface PaginationParams {
    /** Cursor for the next page */
    cursor?: string;

    /** Number of items per page (max 100) */
    limit: number;
}

/**
 * Paginated response wrapper
 */
export interface PaginatedResponse<T> {
    /** Items for this page */
    items: T[];

    /** Cursor for the next page (null if no more pages) */
    nextCursor: string | null;

    /** Total count if available */
    totalCount?: number;

    /** Whether there are more pages */
    hasMore: boolean;
}

/**
 * Standard error response
 */
export interface ErrorResponse {
    /** Error code for programmatic handling */
    code: string;

    /** Human-readable error message */
    message: string;

    /** Additional error details */
    details?: Record<string, unknown>;

    /** Request ID for debugging */
    requestId: string;
}

// =============================================================================
// Ingestion API
// =============================================================================

/**
 * Status of an ingestion job
 */
export enum IngestionStatus {
    PENDING = 'pending',
    FETCHING = 'fetching',
    EXTRACTING = 'extracting',
    WRITING = 'writing',
    COMPLETED = 'completed',
    FAILED = 'failed',
    PARTIAL = 'partial',
}

/**
 * Request to trigger PubMed ingestion
 */
export interface IngestRequest {
    /** List of PubMed IDs to ingest */
    pmids?: PMID[];

    /** Search query for PubMed (alternative to pmids) */
    query?: string;

    /** Maximum papers to fetch (when using query) */
    maxPapers?: number;

    /** Whether to re-process already ingested papers */
    force?: boolean;

    /** Callback URL for webhook notification */
    callbackUrl?: string;
}

/**
 * Response from ingestion request
 */
export interface IngestResponse {
    /** Job ID for tracking */
    jobId: JobId;

    /** Current status */
    status: IngestionStatus;

    /** Number of papers queued */
    paperCount: number;

    /** Estimated completion time in seconds */
    estimatedSeconds?: number;

    /** Message with details */
    message: string;
}

/**
 * Detailed job status
 */
export interface JobStatus {
    jobId: JobId;
    status: IngestionStatus;

    /** Progress metrics */
    progress: {
        total: number;
        completed: number;
        failed: number;
        percentage: number;
    };

    /** Papers processed */
    papers: {
        fetched: number;
        extracted: number;
        written: number;
        skipped: number;
        failed: number;
    };

    /** Entities and relationships created */
    stats: {
        entitiesCreated: number;
        relationshipsCreated: number;
        entitiesUpdated: number;
    };

    /** Error details if failed */
    errors?: Array<{
        pmid: PMID;
        error: string;
        stage: string;
    }>;

    /** Timestamps */
    createdAt: Date;
    startedAt?: Date;
    completedAt?: Date;
}

// =============================================================================
// Query API
// =============================================================================

/**
 * Request for natural language query
 */
export interface QueryRequest {
    /** Natural language question */
    question: string;

    /** Maximum number of hops for graph traversal */
    maxHops?: number;

    /** Filter by entity types */
    entityTypes?: EntityType[];

    /** Filter by relationship types */
    relationTypes?: RelationType[];

    /** Minimum confidence threshold */
    minConfidence?: number;

    /** Maximum number of results */
    maxResults?: number;

    /** Whether to include full graph in response */
    includeGraph?: boolean;

    /** Whether to return reasoning trace */
    explainReasoning?: boolean;
}

/**
 * Reasoning step in the answer
 */
export interface ReasoningStep {
    /** Step number */
    step: number;

    /** Description of this step */
    description: string;

    /** Cypher query executed (if applicable) */
    cypherQuery?: string;

    /** Entities found in this step */
    entities: Entity[];

    /** Relationships traversed */
    relationships: Relationship[];

    /** Time taken for this step in ms */
    durationMs: number;
}

/**
 * Response from natural language query
 */
export interface QueryResponse {
    /** Synthesized answer with inline citations */
    answer: string;

    /** Structured citations for the answer */
    citations: Citation[];

    /** Citation recall metric (0-1) */
    citationRecall: number;

    /** Confidence in the answer (0-1) */
    confidence: number;

    /** Whether there are conflicting sources */
    hasConflicts: boolean;

    /** Entities mentioned in the answer */
    entities: Entity[];

    /** Relationships in the answer */
    relationships: Relationship[];

    /** Reasoning steps (if requested) */
    reasoning?: ReasoningStep[];

    /** Subgraph for visualization (if requested) */
    graph?: GraphExport;

    /** Query performance metrics */
    metrics: {
        totalDurationMs: number;
        graphTraversalMs: number;
        llmSynthesisMs: number;
        tokensUsed: number;
    };
}

// =============================================================================
// Graph API
// =============================================================================

/**
 * Request for graph export
 */
export interface GraphRequest {
    /** Entity IDs to include as seeds */
    entityIds?: string[];

    /** Entity names to search for */
    entityNames?: string[];

    /** Number of hops from seed entities */
    hops?: number;

    /** Filter by entity types */
    entityTypes?: EntityType[];

    /** Filter by relationship types */
    relationTypes?: RelationType[];

    /** Minimum confidence threshold */
    minConfidence?: number;

    /** Maximum nodes to return */
    maxNodes?: number;

    /** Layout algorithm to use */
    layout?: 'force' | 'hierarchical' | 'radial';
}

/**
 * Entity search results
 */
export interface EntitySearchResponse {
    /** Matching entities */
    entities: Entity[];

    /** Search metadata */
    metadata: {
        query: string;
        totalMatches: number;
        durationMs: number;
    };
}

// =============================================================================
// Paper API
// =============================================================================

/**
 * Request for paper details
 */
export interface PaperRequest {
    pmid: PMID;

    /** Whether to include extracted entities */
    includeEntities?: boolean;

    /** Whether to include extracted relationships */
    includeRelationships?: boolean;
}

/**
 * Response with paper details
 */
export interface PaperResponse {
    paper: Paper;

    /** Entities extracted from this paper */
    entities?: Entity[];

    /** Relationships extracted from this paper */
    relationships?: Relationship[];
}

// =============================================================================
// GraphQL Subscription Types
// =============================================================================

/**
 * Real-time ingestion progress update
 */
export interface IngestionProgressEvent {
    jobId: JobId;
    status: IngestionStatus;

    /** Current paper being processed */
    currentPmid?: PMID;

    /** Progress percentage (0-100) */
    progress: number;

    /** Papers completed */
    completed: number;

    /** Total papers */
    total: number;

    /** Latest entity extracted */
    latestEntity?: {
        name: string;
        type: EntityType;
    };

    /** Latest relationship extracted */
    latestRelationship?: {
        source: string;
        type: RelationType;
        target: string;
    };

    /** Message with current activity */
    message: string;

    /** Timestamp */
    timestamp: Date;
}

/**
 * Subscription filter for ingestion events
 */
export interface IngestionSubscriptionFilter {
    jobId?: JobId;
    userId?: UserId;
}

// =============================================================================
// Authentication Types
// =============================================================================

/**
 * User information
 */
export interface User {
    id: UserId;
    email: string;
    name: string;
    createdAt: Date;

    /** User's query history count */
    queryCount: number;

    /** User's ingestion job count */
    jobCount: number;
}

/**
 * Session information
 */
export interface Session {
    id: string;
    userId: UserId;
    query: string;
    response: QueryResponse;
    createdAt: Date;
}

/**
 * Authentication token response
 */
export interface AuthToken {
    accessToken: string;
    tokenType: string;
    expiresIn: number;
    refreshToken?: string;
}
