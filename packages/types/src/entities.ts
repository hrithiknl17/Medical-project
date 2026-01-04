/**
 * Medical Knowledge Graph - Entity Type Definitions
 * 
 * These types define the core biomedical entities and their relationships
 * in the knowledge graph. They are shared between the frontend, backend,
 * and worker applications.
 */

// =============================================================================
// Base Types
// =============================================================================

/**
 * Unique identifier types for type safety
 */
export type PMID = string & { readonly __brand: 'PMID' };
export type EntityId = string & { readonly __brand: 'EntityId' };
export type UserId = string & { readonly __brand: 'UserId' };
export type JobId = string & { readonly __brand: 'JobId' };

/**
 * Helper functions to create branded types
 */
export const createPMID = (value: string): PMID => value as PMID;
export const createEntityId = (value: string): EntityId => value as EntityId;
export const createUserId = (value: string): UserId => value as UserId;
export const createJobId = (value: string): JobId => value as JobId;

// =============================================================================
// Entity Types
// =============================================================================

/**
 * Entity categories in the medical knowledge graph
 */
export enum EntityType {
    DISEASE = 'Disease',
    DRUG = 'Drug',
    GENE = 'Gene',
}

/**
 * External database identifiers for entities
 */
export interface ExternalIds {
    /** MeSH (Medical Subject Headings) ID */
    mesh?: string;
    /** UMLS Concept Unique Identifier */
    umls?: string;
    /** DrugBank ID (for drugs) */
    drugbank?: string;
    /** NCBI Gene ID (for genes) */
    ncbi_gene?: string;
    /** HGNC ID (for genes) */
    hgnc?: string;
    /** OMIM ID (for diseases/genes) */
    omim?: string;
    /** ChEMBL ID (for drugs) */
    chembl?: string;
}

/**
 * Base interface for all entities in the knowledge graph
 */
export interface BaseEntity {
    /** Unique identifier within the graph */
    id: EntityId;

    /** Type of entity */
    type: EntityType;

    /** Canonical name of the entity */
    name: string;

    /** Alternative names and synonyms */
    synonyms: string[];

    /** External database identifiers */
    externalIds: ExternalIds;

    /** Timestamp of first ingestion */
    createdAt: Date;

    /** Timestamp of last update */
    updatedAt: Date;

    /** Number of papers mentioning this entity */
    mentionCount: number;
}

/**
 * Disease entity with specific properties
 */
export interface Disease extends BaseEntity {
    type: EntityType.DISEASE;

    /** ICD-10 code if available */
    icd10Code?: string;

    /** Disease categories (e.g., "neoplasm", "genetic disorder") */
    categories: string[];
}

/**
 * Drug entity with specific properties
 */
export interface Drug extends BaseEntity {
    type: EntityType.DRUG;

    /** Drug categories (e.g., "antineoplastic", "antibiotic") */
    categories: string[];

    /** FDA approval status */
    approvalStatus?: 'approved' | 'investigational' | 'withdrawn';

    /** Mechanism of action if known */
    mechanism?: string;
}

/**
 * Gene entity with specific properties
 */
export interface Gene extends BaseEntity {
    type: EntityType.GENE;

    /** Official gene symbol (e.g., "TP53") */
    symbol: string;

    /** Chromosome location */
    chromosome?: string;

    /** Gene description */
    description?: string;
}

/** Union type for all entities */
export type Entity = Disease | Drug | Gene;

// =============================================================================
// Relationship Types
// =============================================================================

/**
 * Types of relationships between entities
 */
export enum RelationType {
    /** Drug treats disease */
    TREATS = 'TREATS',

    /** Gene is associated with disease */
    ASSOCIATES_WITH = 'ASSOCIATES_WITH',

    /** Drug targets gene/protein */
    TARGETS = 'TARGETS',

    /** Drug interacts with drug */
    INTERACTS_WITH = 'INTERACTS_WITH',

    /** Gene regulates gene */
    REGULATES = 'REGULATES',

    /** Entity causes effect */
    CAUSES = 'CAUSES',
}

/**
 * Evidence for a relationship from a specific paper
 */
export interface Evidence {
    /** PubMed ID of the source paper */
    pmid: PMID;

    /** Extracted sentence supporting the relationship */
    sentence: string;

    /** Position in the abstract (0-indexed) */
    sentenceIndex: number;

    /** Confidence score from extraction (0-1) */
    extractionConfidence: number;

    /** Date the paper was published */
    publicationDate?: Date;
}

/**
 * Relationship between two entities in the knowledge graph
 */
export interface Relationship {
    /** Unique identifier for the relationship */
    id: string;

    /** Type of relationship */
    type: RelationType;

    /** Source entity */
    source: Entity;

    /** Target entity */
    target: Entity;

    /**
     * Aggregated confidence score (0-1)
     * Calculated from multiple evidence sources
     */
    confidence: number;

    /** Number of papers supporting this relationship */
    evidenceCount: number;

    /** List of PMIDs supporting this relationship */
    evidencePmids: PMID[];

    /** Detailed evidence from each paper */
    evidence: Evidence[];

    /** Whether there are conflicting reports */
    hasConflict: boolean;

    /** Direction of relationship if applicable */
    direction?: 'positive' | 'negative' | 'neutral';

    /** Timestamp of first observation */
    firstObserved: Date;

    /** Timestamp of last observation */
    lastObserved: Date;
}

// =============================================================================
// Citation Types
// =============================================================================

/**
 * Paper/publication metadata
 */
export interface Paper {
    /** PubMed ID */
    pmid: PMID;

    /** Paper title */
    title: string;

    /** Abstract text */
    abstract: string;

    /** List of authors */
    authors: string[];

    /** Journal name */
    journal: string;

    /** Publication date */
    publicationDate: Date;

    /** DOI if available */
    doi?: string;

    /** MeSH terms */
    meshTerms: string[];

    /** Keywords */
    keywords: string[];

    /** Hash of abstract for idempotency */
    abstractHash: string;

    /** Whether the paper has been processed */
    processed: boolean;

    /** Number of entities extracted */
    entityCount: number;

    /** Number of relationships extracted */
    relationshipCount: number;

    /** Ingestion timestamp */
    ingestedAt: Date;
}

/**
 * Citation in an answer with context
 */
export interface Citation {
    /** PubMed ID */
    pmid: PMID;

    /** Paper title for display */
    title: string;

    /** Relevant excerpt from the paper */
    excerpt: string;

    /** Relevance score for this citation (0-1) */
    relevanceScore: number;

    /** URL to the paper */
    url: string;
}

// =============================================================================
// Graph Export Types
// =============================================================================

/**
 * Node representation for graph visualization
 */
export interface GraphNode {
    id: string;
    label: string;
    type: EntityType;
    properties: Record<string, unknown>;

    /** For D3.js force simulation */
    x?: number;
    y?: number;
    vx?: number;
    vy?: number;
    fx?: number | null;
    fy?: number | null;
}

/**
 * Edge representation for graph visualization
 */
export interface GraphEdge {
    id: string;
    source: string;
    target: string;
    type: RelationType;
    confidence: number;
    evidenceCount: number;

    /** For styling based on evidence strength */
    weight: number;
}

/**
 * Subgraph export for visualization
 */
export interface GraphExport {
    nodes: GraphNode[];
    edges: GraphEdge[];

    /** Metadata about the export */
    metadata: {
        query: string;
        hops: number;
        timestamp: Date;
        nodeCount: number;
        edgeCount: number;
    };
}
