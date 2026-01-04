/**
 * Medical Knowledge Graph - Shared Types
 * 
 * Main entry point for the types package.
 * Re-exports all types from entity and API modules.
 */

// Entity types
export * from './entities';

// API types
export * from './api';

// Version for compatibility checks
export const TYPES_VERSION = '1.0.0';
