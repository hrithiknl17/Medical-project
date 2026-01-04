"""
Graph Export Routes

Endpoints for exporting subgraphs for visualization.
"""

from typing import List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.db import neo4j_driver, CypherBuilder

router = APIRouter()


class GraphNode(BaseModel):
    """Node in the graph export."""
    id: str
    label: str
    type: str
    properties: dict


class GraphEdge(BaseModel):
    """Edge in the graph export."""
    id: str
    source: str
    target: str
    type: str
    confidence: float
    evidence_count: int


class GraphMetadata(BaseModel):
    """Metadata about the graph export."""
    query: str
    hops: int
    node_count: int
    edge_count: int


class GraphExport(BaseModel):
    """Complete graph export for visualization."""
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    metadata: GraphMetadata


@router.get("", response_model=GraphExport)
async def export_graph(
    entity_ids: Optional[str] = Query(None, description="Comma-separated entity IDs"),
    entity_names: Optional[str] = Query(None, description="Comma-separated entity names"),
    hops: int = Query(default=1, ge=0, le=5),
    entity_types: Optional[str] = Query(None, description="Filter by entity types"),
    relation_types: Optional[str] = Query(None, description="Filter by relationship types"),
    min_confidence: float = Query(default=0.5, ge=0.0, le=1.0),
    max_nodes: int = Query(default=100, ge=1, le=1000),
) -> GraphExport:
    """
    Export a subgraph for visualization.
    
    Start from seed entities and expand by hops.
    Returns nodes and edges in a format suitable for D3.js/Cytoscape.
    """
    nodes: List[GraphNode] = []
    edges: List[GraphEdge] = []
    seen_node_ids: set = set()
    seen_edge_ids: set = set()
    
    # Parse comma-separated lists
    seed_ids = entity_ids.split(",") if entity_ids else []
    seed_names = entity_names.split(",") if entity_names else []
    
    # Find entities by name
    for name in seed_names:
        query, params = CypherBuilder.find_entity_by_name(name.strip())
        results = await neo4j_driver.execute_read(query, params)
        for result in results:
            entity = result.get("e", {})
            entity_id = entity.get("elementId")
            if entity_id and entity_id not in seen_node_ids:
                seed_ids.append(entity_id)
    
    # Expand from seed entities
    for entity_id in seed_ids:
        if entity_id in seen_node_ids:
            continue
            
        query, params = CypherBuilder.expand_neighborhood(
            entity_id,
            hops=hops,
            min_confidence=min_confidence,
            max_nodes=max_nodes,
        )
        results = await neo4j_driver.execute_read(query, params)
        
        for result in results:
            # Add nodes
            for node in result.get("nodes", []):
                node_id = node.get("id")
                if node_id and node_id not in seen_node_ids:
                    seen_node_ids.add(node_id)
                    nodes.append(GraphNode(
                        id=node_id,
                        label=node.get("label", node.get("name", "")),
                        type=node.get("type", "Unknown"),
                        properties=node.get("properties", {}),
                    ))
            
            # Add edges
            for edge in result.get("edges", []):
                edge_id = edge.get("id")
                if edge_id and edge_id not in seen_edge_ids:
                    seen_edge_ids.add(edge_id)
                    edges.append(GraphEdge(
                        id=edge_id,
                        source=edge.get("source", ""),
                        target=edge.get("target", ""),
                        type=edge.get("type", "RELATED_TO"),
                        confidence=edge.get("confidence", 0.5),
                        evidence_count=edge.get("evidenceCount", 0),
                    ))
        
        # Limit total nodes
        if len(nodes) >= max_nodes:
            break
    
    return GraphExport(
        nodes=nodes[:max_nodes],
        edges=edges,
        metadata=GraphMetadata(
            query=entity_names or entity_ids or "all",
            hops=hops,
            node_count=len(nodes),
            edge_count=len(edges),
        ),
    )


@router.get("/entities/search")
async def search_entities(
    query: str = Query(..., min_length=1, max_length=500),
    entity_types: Optional[str] = Query(None, description="Comma-separated entity types"),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """
    Search for entities by name.
    
    Returns matching entities for autocomplete/search UI.
    """
    # Build search query
    types_filter = ""
    if entity_types:
        types = [t.strip() for t in entity_types.split(",")]
        types_filter = f"AND ({' OR '.join(f'e:{t}' for t in types)})"
    
    cypher_query = f"""
        MATCH (e)
        WHERE (e:Disease OR e:Drug OR e:Gene)
          {types_filter}
          AND (
            toLower(e.name) CONTAINS toLower($query)
            OR ANY(s IN e.synonyms WHERE toLower(s) CONTAINS toLower($query))
          )
        RETURN e
        LIMIT $limit
    """
    
    results = await neo4j_driver.execute_read(
        cypher_query,
        {"query": query, "limit": limit},
    )
    
    entities = []
    for result in results:
        entity = result.get("e", {})
        entities.append({
            "id": entity.get("elementId"),
            "name": entity.get("name"),
            "type": entity.get("labels", ["Unknown"])[0] if isinstance(entity.get("labels"), list) else "Unknown",
            "synonyms": entity.get("synonyms", []),
            "mention_count": entity.get("mention_count", 0),
        })
    
    return {
        "entities": entities,
        "metadata": {
            "query": query,
            "total_matches": len(entities),
        },
    }
