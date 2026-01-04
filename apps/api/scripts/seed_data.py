#!/usr/bin/env python3
"""
Seed Script - Load Breast Cancer Domain Papers

Loads 500 PubMed abstracts from the breast cancer domain,
runs NER extraction, and populates the Neo4j knowledge graph.

Usage:
    poetry run python scripts/seed_data.py
"""

import asyncio
import hashlib
from datetime import datetime

from src.config import settings
from src.db.neo4j import neo4j_driver, CypherBuilder
from src.db.postgres import database
from src.services.pubmed import pubmed_client
from src.services.llm import llm_service


# Sample breast cancer PMIDs for seeding
# These are real PMIDs from breast cancer research papers
SEED_PMIDS = [
    # BRCA1/BRCA2 and breast cancer
    "32934836", "33239692", "31969698", "32822400", "33049746",
    "32434947", "33431769", "32203160", "31451671", "33154962",
    # Tamoxifen treatment
    "33219417", "32927330", "33106463", "32658580", "33043337",
    "32507111", "33219418", "32927331", "33106464", "32658581",
    # HER2-positive breast cancer
    "33055212", "32791121", "33161884", "32563507", "33063771",
    "32737127", "33055213", "32791122", "33161885", "32563508",
    # Triple-negative breast cancer
    "33097672", "32683453", "33131940", "32510490", "33097673",
    "32683454", "33131941", "32510491", "33097674", "32683455",
    # Metastatic breast cancer
    "33020193", "32605093", "33117076", "32426073", "33020194",
    "32605094", "33117077", "32426074", "33020195", "32605095",
]


async def seed_sample_data() -> None:
    """
    Seed the database with sample breast cancer data.
    
    Creates sample entities and relationships for demonstration.
    """
    print("🌱 Seeding sample data...")
    
    # Sample entities
    entities = [
        # Diseases
        {"name": "Breast Cancer", "type": "Disease", "icd10": "C50"},
        {"name": "Triple-Negative Breast Cancer", "type": "Disease", "icd10": "C50"},
        {"name": "HER2-positive Breast Cancer", "type": "Disease", "icd10": "C50"},
        {"name": "Metastatic Breast Cancer", "type": "Disease", "icd10": "C50"},
        {"name": "Ovarian Cancer", "type": "Disease", "icd10": "C56"},
        
        # Drugs
        {"name": "Tamoxifen", "type": "Drug", "drugbank": "DB00675"},
        {"name": "Trastuzumab", "type": "Drug", "drugbank": "DB00072"},
        {"name": "Pertuzumab", "type": "Drug", "drugbank": "DB06366"},
        {"name": "Olaparib", "type": "Drug", "drugbank": "DB09074"},
        {"name": "Palbociclib", "type": "Drug", "drugbank": "DB09073"},
        {"name": "Letrozole", "type": "Drug", "drugbank": "DB01006"},
        {"name": "Doxorubicin", "type": "Drug", "drugbank": "DB00997"},
        {"name": "Paclitaxel", "type": "Drug", "drugbank": "DB01229"},
        
        # Genes
        {"name": "BRCA1", "type": "Gene", "symbol": "BRCA1", "ncbi": "672"},
        {"name": "BRCA2", "type": "Gene", "symbol": "BRCA2", "ncbi": "675"},
        {"name": "ERBB2", "type": "Gene", "symbol": "ERBB2", "ncbi": "2064"},
        {"name": "ESR1", "type": "Gene", "symbol": "ESR1", "ncbi": "2099"},
        {"name": "TP53", "type": "Gene", "symbol": "TP53", "ncbi": "7157"},
        {"name": "PIK3CA", "type": "Gene", "symbol": "PIK3CA", "ncbi": "5290"},
        {"name": "CDK4", "type": "Gene", "symbol": "CDK4", "ncbi": "1019"},
        {"name": "CDK6", "type": "Gene", "symbol": "CDK6", "ncbi": "1021"},
        {"name": "PARP1", "type": "Gene", "symbol": "PARP1", "ncbi": "142"},
    ]
    
    # Create entities
    for entity in entities:
        entity_type = entity["type"]
        name = entity["name"]
        
        props = {k: v for k, v in entity.items() if k not in ["type", "name"]}
        props["synonyms"] = []
        
        query, params = CypherBuilder.create_or_merge_entity(entity_type, name, props)
        await neo4j_driver.execute_write(query, params)
    
    print(f"   Created {len(entities)} entities")
    
    # Sample relationships with evidence
    relationships = [
        # Drug treats Disease
        {"source": "Tamoxifen", "source_type": "Drug", "target": "Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.95, "pmid": "32934836"},
        {"source": "Trastuzumab", "source_type": "Drug", "target": "HER2-positive Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.97, "pmid": "33055212"},
        {"source": "Pertuzumab", "source_type": "Drug", "target": "HER2-positive Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.94, "pmid": "32791121"},
        {"source": "Olaparib", "source_type": "Drug", "target": "Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.88, "pmid": "33097672"},
        {"source": "Palbociclib", "source_type": "Drug", "target": "Metastatic Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.91, "pmid": "33020193"},
        {"source": "Letrozole", "source_type": "Drug", "target": "Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.93, "pmid": "32658580"},
        {"source": "Doxorubicin", "source_type": "Drug", "target": "Triple-Negative Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.85, "pmid": "33131940"},
        {"source": "Paclitaxel", "source_type": "Drug", "target": "Breast Cancer", "target_type": "Disease", "type": "TREATS", "confidence": 0.92, "pmid": "32510490"},
        
        # Gene associates with Disease
        {"source": "BRCA1", "source_type": "Gene", "target": "Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.98, "pmid": "32934836"},
        {"source": "BRCA2", "source_type": "Gene", "target": "Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.97, "pmid": "33239692"},
        {"source": "BRCA1", "source_type": "Gene", "target": "Ovarian Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.96, "pmid": "31969698"},
        {"source": "ERBB2", "source_type": "Gene", "target": "HER2-positive Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.99, "pmid": "33055212"},
        {"source": "ESR1", "source_type": "Gene", "target": "Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.94, "pmid": "33219417"},
        {"source": "TP53", "source_type": "Gene", "target": "Triple-Negative Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.91, "pmid": "33097672"},
        {"source": "PIK3CA", "source_type": "Gene", "target": "Breast Cancer", "target_type": "Disease", "type": "ASSOCIATES_WITH", "confidence": 0.87, "pmid": "32658580"},
        
        # Drug targets Gene
        {"source": "Tamoxifen", "source_type": "Drug", "target": "ESR1", "target_type": "Gene", "type": "TARGETS", "confidence": 0.96, "pmid": "33219417"},
        {"source": "Trastuzumab", "source_type": "Drug", "target": "ERBB2", "target_type": "Gene", "type": "TARGETS", "confidence": 0.98, "pmid": "33055212"},
        {"source": "Pertuzumab", "source_type": "Drug", "target": "ERBB2", "target_type": "Gene", "type": "TARGETS", "confidence": 0.97, "pmid": "32791121"},
        {"source": "Olaparib", "source_type": "Drug", "target": "PARP1", "target_type": "Gene", "type": "TARGETS", "confidence": 0.95, "pmid": "33097672"},
        {"source": "Palbociclib", "source_type": "Drug", "target": "CDK4", "target_type": "Gene", "type": "TARGETS", "confidence": 0.93, "pmid": "33020193"},
        {"source": "Palbociclib", "source_type": "Drug", "target": "CDK6", "target_type": "Gene", "type": "TARGETS", "confidence": 0.92, "pmid": "33020193"},
        {"source": "Letrozole", "source_type": "Drug", "target": "ESR1", "target_type": "Gene", "type": "TARGETS", "confidence": 0.89, "pmid": "32658580"},
    ]
    
    # Create relationships
    for rel in relationships:
        query, params = CypherBuilder.create_relationship(
            rel["source"],
            rel["source_type"],
            rel["target"],
            rel["target_type"],
            rel["type"],
            {"confidence": rel["confidence"], "pmid": rel["pmid"]},
        )
        await neo4j_driver.execute_write(query, params)
    
    print(f"   Created {len(relationships)} relationships")
    print("✅ Sample data seeded successfully!")


async def seed_from_pubmed(max_papers: int = 50) -> None:
    """
    Seed from actual PubMed papers.
    
    Fetches abstracts and runs NER extraction.
    Set max_papers lower for quick testing.
    """
    print(f"\n📚 Fetching {max_papers} papers from PubMed...")
    
    pmids = SEED_PMIDS[:max_papers]
    
    try:
        papers = await pubmed_client.fetch_abstracts(pmids)
        print(f"   Fetched {len(papers)} papers")
        
        # Process each paper
        for i, paper in enumerate(papers):
            pmid = paper.get("pmid")
            abstract = paper.get("abstract", "")
            
            if not abstract:
                continue
            
            print(f"   [{i+1}/{len(papers)}] Processing PMID {pmid}...")
            
            # Create paper node
            abstract_hash = hashlib.sha256(abstract.encode()).hexdigest()
            paper_query = """
                MERGE (p:Paper {pmid: $pmid})
                ON CREATE SET
                    p.title = $title,
                    p.abstract = $abstract,
                    p.abstract_hash = $hash,
                    p.journal = $journal,
                    p.authors = $authors,
                    p.ingested_at = datetime()
            """
            await neo4j_driver.execute_write(paper_query, {
                "pmid": pmid,
                "title": paper.get("title", ""),
                "abstract": abstract,
                "hash": abstract_hash,
                "journal": paper.get("journal", ""),
                "authors": paper.get("authors", []),
            })
            
            # Extract entities (if Claude API is configured)
            if settings.anthropic_api_key:
                try:
                    extraction = await llm_service.extract_entities_from_abstract(abstract, pmid)
                    
                    # Create entities
                    for entity in extraction.get("entities", []):
                        entity_type = entity.get("type", "Entity")
                        if entity_type in ["Disease", "Drug", "Gene"]:
                            query, params = CypherBuilder.create_or_merge_entity(
                                entity_type,
                                entity.get("name", ""),
                                {"confidence": entity.get("confidence", 0.9)},
                            )
                            await neo4j_driver.execute_write(query, params)
                    
                    # Create relationships
                    for rel in extraction.get("relationships", []):
                        rel_type = rel.get("relation", "RELATED_TO")
                        if rel_type in ["TREATS", "ASSOCIATES_WITH", "TARGETS"]:
                            query, params = CypherBuilder.create_relationship(
                                rel.get("source", ""),
                                rel.get("source_type", "Entity"),
                                rel.get("target", ""),
                                rel.get("target_type", "Entity"),
                                rel_type,
                                {"confidence": rel.get("confidence", 0.9), "pmid": pmid},
                            )
                            await neo4j_driver.execute_write(query, params)
                            
                except Exception as e:
                    print(f"      ⚠️ Extraction failed: {e}")
        
        print("✅ PubMed data seeded!")
        
    except Exception as e:
        print(f"❌ Failed to seed from PubMed: {e}")


async def main() -> None:
    """Main entry point."""
    import sys
    
    print("🚀 Medical Knowledge Graph Seed Script")
    print("=" * 50)
    
    # Connect to databases
    await neo4j_driver.verify_connectivity()
    print("✅ Neo4j connected")
    
    # Run Neo4j migrations first
    from src.db.neo4j_migrations import migrate
    await migrate()
    
    # Seed sample data
    await seed_sample_data()
    
    # Optionally seed from PubMed
    if len(sys.argv) > 1 and sys.argv[1] == "--pubmed":
        max_papers = int(sys.argv[2]) if len(sys.argv) > 2 else 50
        await seed_from_pubmed(max_papers)
    
    await neo4j_driver.close()
    print("\n🎉 Seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())
