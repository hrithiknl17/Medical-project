/**
 * Medical Knowledge Graph - API Client
 * 
 * Type-safe API client for communicating with the FastAPI backend.
 * Uses fetch with proper error handling and type inference.
 */

import type {
    IngestRequest,
    IngestResponse,
    JobStatus,
    QueryRequest,
    QueryResponse,
    GraphRequest,
    GraphExport,
    PaperResponse,
    EntitySearchResponse,
    Session,
} from '@medgraph/types';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/**
 * Custom error class for API errors
 */
export class ApiError extends Error {
    constructor(
        message: string,
        public status: number,
        public code?: string,
        public details?: Record<string, unknown>
    ) {
        super(message);
        this.name = 'ApiError';
    }
}

/**
 * Generic fetch wrapper with error handling
 */
async function fetchApi<T>(
    endpoint: string,
    options?: RequestInit
): Promise<T> {
    const url = `${API_BASE}${endpoint}`;

    const response = await fetch(url, {
        ...options,
        headers: {
            'Content-Type': 'application/json',
            ...options?.headers,
        },
    });

    if (!response.ok) {
        let errorData: { code?: string; message?: string; details?: Record<string, unknown> } = {};
        try {
            errorData = await response.json();
        } catch {
            // Response might not be JSON
        }

        throw new ApiError(
            errorData.message || `HTTP ${response.status}: ${response.statusText}`,
            response.status,
            errorData.code,
            errorData.details
        );
    }

    return response.json();
}

/**
 * API client with typed methods
 */
export const api = {
    /**
     * Submit a natural language query
     */
    async query(request: QueryRequest): Promise<QueryResponse> {
        return fetchApi<QueryResponse>('/query', {
            method: 'POST',
            body: JSON.stringify(request),
        });
    },

    /**
     * Trigger PubMed ingestion
     */
    async ingest(request: IngestRequest): Promise<IngestResponse> {
        return fetchApi<IngestResponse>('/ingest', {
            method: 'POST',
            body: JSON.stringify(request),
        });
    },

    /**
     * Get ingestion job status
     */
    async getJobStatus(jobId: string): Promise<JobStatus> {
        return fetchApi<JobStatus>(`/jobs/${jobId}`);
    },

    /**
     * Export subgraph for visualization
     */
    async getGraph(request: GraphRequest): Promise<GraphExport> {
        const params = new URLSearchParams();
        if (request.entityIds) params.set('entity_ids', request.entityIds.join(','));
        if (request.entityNames) params.set('entity_names', request.entityNames.join(','));
        if (request.hops) params.set('hops', request.hops.toString());
        if (request.minConfidence) params.set('min_confidence', request.minConfidence.toString());
        if (request.maxNodes) params.set('max_nodes', request.maxNodes.toString());

        return fetchApi<GraphExport>(`/graph?${params.toString()}`);
    },

    /**
     * Search for entities
     */
    async searchEntities(query: string, limit = 20): Promise<EntitySearchResponse> {
        const params = new URLSearchParams({ query, limit: limit.toString() });
        return fetchApi<EntitySearchResponse>(`/entities/search?${params.toString()}`);
    },

    /**
     * Get paper by PMID
     */
    async getPaper(pmid: string): Promise<PaperResponse> {
        return fetchApi<PaperResponse>(`/papers/${pmid}`);
    },

    /**
     * Get user's query sessions
     */
    async getSessions(): Promise<Session[]> {
        return fetchApi<Session[]>('/sessions');
    },

    /**
     * Health check
     */
    async health(): Promise<{ status: string; version: string }> {
        return fetchApi('/health');
    },
};

/**
 * WebSocket client for real-time ingestion progress
 */
export function createIngestionWebSocket(
    jobId: string,
    onProgress: (event: unknown) => void,
    onError?: (error: Event) => void
): WebSocket {
    const wsUrl = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';
    const ws = new WebSocket(`${wsUrl}/ws/ingestion/${jobId}`);

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            onProgress(data);
        } catch (e) {
            console.error('Failed to parse WebSocket message:', e);
        }
    };

    ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        onError?.(error);
    };

    return ws;
}
