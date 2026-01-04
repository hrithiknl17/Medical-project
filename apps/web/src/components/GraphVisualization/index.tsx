'use client';

import { useEffect, useRef, useState, useCallback } from 'react';
import * as d3 from 'd3';

import type { EntityType, GraphExport, GraphNode, GraphEdge, RelationType } from '@medgraph/types';

import styles from './GraphVisualization.module.css';

/**
 * Entity type to color mapping
 */
const ENTITY_COLORS: Record<EntityType, string> = {
    Disease: '#ef4444',
    Drug: '#3b82f6',
    Gene: '#10b981',
};

/**
 * Relationship type to color mapping for edges
 */
const RELATION_COLORS: Record<RelationType, string> = {
    TREATS: '#3b82f6',
    ASSOCIATES_WITH: '#f59e0b',
    TARGETS: '#8b5cf6',
    INTERACTS_WITH: '#06b6d4',
    REGULATES: '#10b981',
    CAUSES: '#ef4444',
};

interface GraphVisualizationProps {
    data?: GraphExport;
    onNodeClick?: (node: GraphNode) => void;
    onEdgeClick?: (edge: GraphEdge) => void;
    width?: number;
    height?: number;
}

/**
 * Interactive D3.js Force-Directed Graph Visualization
 * 
 * Displays the knowledge graph with:
 * - Color-coded nodes by entity type (Disease, Drug, Gene)
 * - Weighted edges based on confidence
 * - Interactive pan, zoom, and node dragging
 * - Tooltips with entity details
 */
export function GraphVisualization({
    data,
    onNodeClick,
    onEdgeClick,
    width = 900,
    height = 600,
}: GraphVisualizationProps) {
    const svgRef = useRef<SVGSVGElement>(null);
    const containerRef = useRef<HTMLDivElement>(null);
    const [dimensions, setDimensions] = useState({ width, height });
    const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
    const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);

    // Update dimensions on resize
    useEffect(() => {
        const updateDimensions = () => {
            if (containerRef.current) {
                const rect = containerRef.current.getBoundingClientRect();
                setDimensions({
                    width: rect.width || width,
                    height: rect.height || height,
                });
            }
        };

        updateDimensions();
        window.addEventListener('resize', updateDimensions);
        return () => window.removeEventListener('resize', updateDimensions);
    }, [width, height]);

    // D3 force simulation and rendering
    useEffect(() => {
        if (!svgRef.current || !data) return;

        const svg = d3.select(svgRef.current);
        svg.selectAll('*').remove();

        const { width: w, height: h } = dimensions;

        // Create container group for zoom/pan
        const g = svg.append('g').attr('class', 'graph-container');

        // Zoom behavior
        const zoom = d3.zoom<SVGSVGElement, unknown>()
            .scaleExtent([0.1, 4])
            .on('zoom', (event) => {
                g.attr('transform', event.transform);
            });

        svg.call(zoom);

        // Prepare data with proper typing for D3
        type SimNode = GraphNode & d3.SimulationNodeDatum;
        type SimLink = {
            source: SimNode | string;
            target: SimNode | string;
            edge: GraphEdge;
        };

        const nodes: SimNode[] = data.nodes.map((n) => ({ ...n }));
        const links: SimLink[] = data.edges.map((e) => ({
            source: e.source,
            target: e.target,
            edge: e,
        }));

        // Create node lookup for links
        const nodeById = new Map(nodes.map((n) => [n.id, n]));

        // Force simulation
        const simulation = d3.forceSimulation(nodes)
            .force('link', d3.forceLink<SimNode, SimLink>(links)
                .id((d) => d.id)
                .distance(100)
                .strength((d) => d.edge.confidence * 0.5))
            .force('charge', d3.forceManyBody().strength(-300))
            .force('center', d3.forceCenter(w / 2, h / 2))
            .force('collision', d3.forceCollide().radius(35));

        // Arrow markers for directed edges
        svg.append('defs').selectAll('marker')
            .data(Object.keys(RELATION_COLORS))
            .join('marker')
            .attr('id', (d) => `arrow-${d}`)
            .attr('viewBox', '0 -5 10 10')
            .attr('refX', 25)
            .attr('refY', 0)
            .attr('markerWidth', 6)
            .attr('markerHeight', 6)
            .attr('orient', 'auto')
            .append('path')
            .attr('fill', (d) => RELATION_COLORS[d as RelationType])
            .attr('d', 'M0,-5L10,0L0,5');

        // Draw edges
        const link = g.append('g')
            .attr('class', 'links')
            .selectAll('line')
            .data(links)
            .join('line')
            .attr('class', styles.edge)
            .attr('stroke', (d) => RELATION_COLORS[d.edge.type] || '#666')
            .attr('stroke-width', (d) => Math.max(1, d.edge.confidence * 3))
            .attr('stroke-opacity', (d) => 0.3 + d.edge.confidence * 0.5)
            .attr('marker-end', (d) => `url(#arrow-${d.edge.type})`)
            .on('click', (event, d) => {
                event.stopPropagation();
                onEdgeClick?.(d.edge);
            });

        // Draw edge labels
        const linkLabels = g.append('g')
            .attr('class', 'link-labels')
            .selectAll('text')
            .data(links)
            .join('text')
            .attr('class', styles.edgeLabel)
            .attr('font-size', '8px')
            .attr('fill', 'var(--color-text-muted)')
            .text((d) => d.edge.type.replace('_', ' '));

        // Draw nodes
        const node = g.append('g')
            .attr('class', 'nodes')
            .selectAll('g')
            .data(nodes)
            .join('g')
            .attr('class', styles.node)
            .call(d3.drag<SVGGElement, SimNode>()
                .on('start', (event, d) => {
                    if (!event.active) simulation.alphaTarget(0.3).restart();
                    d.fx = d.x;
                    d.fy = d.y;
                })
                .on('drag', (event, d) => {
                    d.fx = event.x;
                    d.fy = event.y;
                })
                .on('end', (event, d) => {
                    if (!event.active) simulation.alphaTarget(0);
                    d.fx = null;
                    d.fy = null;
                }));

        // Node circles
        node.append('circle')
            .attr('r', 20)
            .attr('fill', (d) => ENTITY_COLORS[d.type])
            .attr('stroke', 'var(--color-bg-primary)')
            .attr('stroke-width', 2)
            .on('mouseenter', (event, d) => setHoveredNode(d))
            .on('mouseleave', () => setHoveredNode(null))
            .on('click', (event, d) => {
                event.stopPropagation();
                setSelectedNode(d);
                onNodeClick?.(d);
            });

        // Node labels
        node.append('text')
            .attr('dy', 30)
            .attr('text-anchor', 'middle')
            .attr('class', styles.nodeLabel)
            .attr('fill', 'var(--color-text-primary)')
            .attr('font-size', '11px')
            .attr('font-weight', '500')
            .text((d) => d.label.length > 15 ? d.label.slice(0, 15) + '...' : d.label);

        // Node type badges
        node.append('text')
            .attr('dy', -25)
            .attr('text-anchor', 'middle')
            .attr('fill', (d) => ENTITY_COLORS[d.type])
            .attr('font-size', '9px')
            .attr('font-weight', '600')
            .text((d) => d.type.toUpperCase());

        // Update positions on simulation tick
        simulation.on('tick', () => {
            link
                .attr('x1', (d) => (d.source as SimNode).x!)
                .attr('y1', (d) => (d.source as SimNode).y!)
                .attr('x2', (d) => (d.target as SimNode).x!)
                .attr('y2', (d) => (d.target as SimNode).y!);

            linkLabels
                .attr('x', (d) => ((d.source as SimNode).x! + (d.target as SimNode).x!) / 2)
                .attr('y', (d) => ((d.source as SimNode).y! + (d.target as SimNode).y!) / 2);

            node.attr('transform', (d) => `translate(${d.x},${d.y})`);
        });

        // Click on background to deselect
        svg.on('click', () => {
            setSelectedNode(null);
        });

        // Cleanup
        return () => {
            simulation.stop();
        };
    }, [data, dimensions, onNodeClick, onEdgeClick]);

    // Generate sample data if none provided
    const sampleData: GraphExport = data || {
        nodes: [
            { id: '1', label: 'Breast Cancer', type: 'Disease' as EntityType, properties: {} },
            { id: '2', label: 'Tamoxifen', type: 'Drug' as EntityType, properties: {} },
            { id: '3', label: 'ESR1', type: 'Gene' as EntityType, properties: {} },
            { id: '4', label: 'Trastuzumab', type: 'Drug' as EntityType, properties: {} },
            { id: '5', label: 'ERBB2', type: 'Gene' as EntityType, properties: {} },
            { id: '6', label: 'Metastasis', type: 'Disease' as EntityType, properties: {} },
        ],
        edges: [
            { id: 'e1', source: '2', target: '1', type: 'TREATS' as RelationType, confidence: 0.95, evidenceCount: 42, weight: 1 },
            { id: 'e2', source: '2', target: '3', type: 'TARGETS' as RelationType, confidence: 0.88, evidenceCount: 28, weight: 1 },
            { id: 'e3', source: '3', target: '1', type: 'ASSOCIATES_WITH' as RelationType, confidence: 0.92, evidenceCount: 156, weight: 1 },
            { id: 'e4', source: '4', target: '1', type: 'TREATS' as RelationType, confidence: 0.91, evidenceCount: 67, weight: 1 },
            { id: 'e5', source: '4', target: '5', type: 'TARGETS' as RelationType, confidence: 0.96, evidenceCount: 89, weight: 1 },
            { id: 'e6', source: '5', target: '1', type: 'ASSOCIATES_WITH' as RelationType, confidence: 0.94, evidenceCount: 203, weight: 1 },
            { id: 'e7', source: '1', target: '6', type: 'CAUSES' as RelationType, confidence: 0.76, evidenceCount: 34, weight: 1 },
        ],
        metadata: {
            query: 'Sample data',
            hops: 2,
            timestamp: new Date(),
            nodeCount: 6,
            edgeCount: 7,
        },
    };

    return (
        <div className={styles.container} ref={containerRef}>
            <div className={styles.graphWrapper}>
                <svg
                    ref={svgRef}
                    width={dimensions.width}
                    height={dimensions.height}
                    className={styles.svg}
                />

                {/* Legend */}
                <div className={styles.legend}>
                    <div className={styles.legendTitle}>Entity Types</div>
                    {Object.entries(ENTITY_COLORS).map(([type, color]) => (
                        <div key={type} className={styles.legendItem}>
                            <span
                                className={styles.legendColor}
                                style={{ backgroundColor: color }}
                            />
                            <span>{type}</span>
                        </div>
                    ))}
                </div>

                {/* Tooltip for hovered node */}
                {hoveredNode && (
                    <div className={styles.tooltip}>
                        <div className={styles.tooltipTitle}>{hoveredNode.label}</div>
                        <div
                            className={styles.tooltipType}
                            style={{ color: ENTITY_COLORS[hoveredNode.type] }}
                        >
                            {hoveredNode.type}
                        </div>
                    </div>
                )}
            </div>

            {/* Selected node details panel */}
            {selectedNode && (
                <div className={styles.detailsPanel}>
                    <div className={styles.detailsHeader}>
                        <h3>{selectedNode.label}</h3>
                        <button
                            className={styles.closeButton}
                            onClick={() => setSelectedNode(null)}
                        >
                            ×
                        </button>
                    </div>
                    <div
                        className={styles.detailsType}
                        style={{ color: ENTITY_COLORS[selectedNode.type] }}
                    >
                        {selectedNode.type}
                    </div>
                    <div className={styles.detailsProperties}>
                        {Object.entries(selectedNode.properties).map(([key, value]) => (
                            <div key={key} className={styles.property}>
                                <span className={styles.propertyKey}>{key}:</span>
                                <span className={styles.propertyValue}>{String(value)}</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
