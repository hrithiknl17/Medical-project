"""
Neo4j Schema Migrations

Cypher-based migrations for Neo4j schema management.
Includes constraints, indexes, and full-text search setup.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import List

from src.db.neo4j import neo4j_driver
from src.db.redis import redis_client


@dataclass
class Migration:
    """A Neo4j schema migration."""

    version: int
    name: str
    description: str
    up: List[str]  # Cypher queries to apply
    down: List[str]  # Cypher queries to rollback


# =============================================================================
# Migration Definitions
# =============================================================================

MIGRATIONS: List[Migration] = [
    Migration(
        version=1,
        name="initial_constraints",
        description="Create uniqueness constraints for entity names",
        up=[
            # Disease constraints
            "CREATE CONSTRAINT disease_name IF NOT EXISTS FOR (d:Disease) REQUIRE d.name IS UNIQUE",
            # Drug constraints  
            "CREATE CONSTRAINT drug_name IF NOT EXISTS FOR (d:Drug) REQUIRE d.name IS UNIQUE",
            # Gene constraints
            "CREATE CONSTRAINT gene_name IF NOT EXISTS FOR (g:Gene) REQUIRE g.name IS UNIQUE",
            # Paper constraints
            "CREATE CONSTRAINT paper_pmid IF NOT EXISTS FOR (p:Paper) REQUIRE p.pmid IS UNIQUE",
            "CREATE CONSTRAINT paper_hash IF NOT EXISTS FOR (p:Paper) REQUIRE p.abstract_hash IS UNIQUE",
        ],
        down=[
            "DROP CONSTRAINT disease_name IF EXISTS",
            "DROP CONSTRAINT drug_name IF EXISTS",
            "DROP CONSTRAINT gene_name IF EXISTS",
            "DROP CONSTRAINT paper_pmid IF EXISTS",
            "DROP CONSTRAINT paper_hash IF EXISTS",
        ],
    ),
    Migration(
        version=2,
        name="entity_indexes",
        description="Create indexes for entity lookups",
        up=[
            # Indexes for common queries
            "CREATE INDEX disease_synonyms IF NOT EXISTS FOR (d:Disease) ON (d.synonyms)",
            "CREATE INDEX drug_synonyms IF NOT EXISTS FOR (d:Drug) ON (d.synonyms)",
            "CREATE INDEX gene_symbol IF NOT EXISTS FOR (g:Gene) ON (g.symbol)",
            "CREATE INDEX gene_synonyms IF NOT EXISTS FOR (g:Gene) ON (g.synonyms)",
            # Composite indexes for filtering
            "CREATE INDEX entity_created IF NOT EXISTS FOR (n:Disease) ON (n.created_at)",
            "CREATE INDEX entity_mentions IF NOT EXISTS FOR (n:Disease) ON (n.mention_count)",
        ],
        down=[
            "DROP INDEX disease_synonyms IF EXISTS",
            "DROP INDEX drug_synonyms IF EXISTS",
            "DROP INDEX gene_symbol IF EXISTS",
            "DROP INDEX gene_synonyms IF EXISTS",
            "DROP INDEX entity_created IF EXISTS",
            "DROP INDEX entity_mentions IF EXISTS",
        ],
    ),
    Migration(
        version=3,
        name="relationship_indexes",
        description="Create indexes for relationship traversal",
        up=[
            # Relationship property indexes
            "CREATE INDEX rel_confidence IF NOT EXISTS FOR ()-[r:TREATS]-() ON (r.confidence)",
            "CREATE INDEX rel_assoc_conf IF NOT EXISTS FOR ()-[r:ASSOCIATES_WITH]-() ON (r.confidence)",
            "CREATE INDEX rel_targets_conf IF NOT EXISTS FOR ()-[r:TARGETS]-() ON (r.confidence)",
        ],
        down=[
            "DROP INDEX rel_confidence IF EXISTS",
            "DROP INDEX rel_assoc_conf IF EXISTS",
            "DROP INDEX rel_targets_conf IF EXISTS",
        ],
    ),
    Migration(
        version=4,
        name="fulltext_search",
        description="Create full-text indexes for entity search",
        up=[
            # Full-text index across all entity types
            """
            CREATE FULLTEXT INDEX entity_search IF NOT EXISTS
            FOR (n:Disease|Drug|Gene)
            ON EACH [n.name, n.synonyms]
            OPTIONS {
                indexConfig: {
                    `fulltext.analyzer`: 'english',
                    `fulltext.eventually_consistent`: true
                }
            }
            """,
            # Full-text index for paper abstracts
            """
            CREATE FULLTEXT INDEX paper_search IF NOT EXISTS
            FOR (p:Paper)
            ON EACH [p.title, p.abstract]
            OPTIONS {
                indexConfig: {
                    `fulltext.analyzer`: 'english',
                    `fulltext.eventually_consistent`: true
                }
            }
            """,
        ],
        down=[
            "DROP INDEX entity_search IF EXISTS",
            "DROP INDEX paper_search IF EXISTS",
        ],
    ),
    Migration(
        version=5,
        name="external_id_indexes",
        description="Create indexes for external database IDs",
        up=[
            "CREATE INDEX disease_mesh IF NOT EXISTS FOR (d:Disease) ON (d.mesh_id)",
            "CREATE INDEX drug_drugbank IF NOT EXISTS FOR (d:Drug) ON (d.drugbank_id)",
            "CREATE INDEX gene_ncbi IF NOT EXISTS FOR (g:Gene) ON (g.ncbi_gene_id)",
            "CREATE INDEX gene_hgnc IF NOT EXISTS FOR (g:Gene) ON (g.hgnc_id)",
        ],
        down=[
            "DROP INDEX disease_mesh IF EXISTS",
            "DROP INDEX drug_drugbank IF EXISTS",
            "DROP INDEX gene_ncbi IF EXISTS",
            "DROP INDEX gene_hgnc IF EXISTS",
        ],
    ),
]


# =============================================================================
# Migration Runner
# =============================================================================


async def get_current_version() -> int:
    """Get the current schema version from Neo4j."""
    query = """
        MATCH (m:_Migration)
        RETURN max(m.version) as version
    """
    result = await neo4j_driver.execute_read(query)
    if result and result[0].get("version"):
        return result[0]["version"]
    return 0


async def record_migration(version: int, name: str) -> None:
    """Record a migration as applied."""
    query = """
        MERGE (m:_Migration {version: $version})
        SET m.name = $name,
            m.applied_at = datetime()
    """
    await neo4j_driver.execute_write(query, {"version": version, "name": name})


async def remove_migration_record(version: int) -> None:
    """Remove a migration record."""
    query = """
        MATCH (m:_Migration {version: $version})
        DELETE m
    """
    await neo4j_driver.execute_write(query, {"version": version})


async def migrate(target_version: int | None = None) -> None:
    """
    Run migrations up to target version.
    
    If target_version is None, runs all pending migrations.
    """
    current = await get_current_version()
    target = target_version or max(m.version for m in MIGRATIONS)
    
    print(f"Current version: {current}")
    print(f"Target version: {target}")
    
    if current >= target:
        print("No migrations to apply.")
        return
    
    # Get migrations to apply
    pending = [m for m in MIGRATIONS if current < m.version <= target]
    pending.sort(key=lambda m: m.version)
    
    for migration in pending:
        print(f"\n🔄 Applying migration {migration.version}: {migration.name}")
        print(f"   {migration.description}")
        
        for query in migration.up:
            try:
                await neo4j_driver.execute_write(query.strip())
            except Exception as e:
                print(f"   ❌ Failed: {e}")
                raise
        
        await record_migration(migration.version, migration.name)
        print(f"   ✅ Applied")
    
    print(f"\n✅ Migrated to version {target}")


async def rollback(target_version: int = 0) -> None:
    """
    Rollback migrations to target version.
    """
    current = await get_current_version()
    
    if current <= target_version:
        print(f"Already at version {current}, nothing to rollback.")
        return
    
    # Get migrations to rollback (in reverse order)
    to_rollback = [m for m in MIGRATIONS if target_version < m.version <= current]
    to_rollback.sort(key=lambda m: m.version, reverse=True)
    
    for migration in to_rollback:
        print(f"\n🔄 Rolling back migration {migration.version}: {migration.name}")
        
        for query in migration.down:
            try:
                await neo4j_driver.execute_write(query.strip())
            except Exception as e:
                print(f"   ⚠️ Warning: {e}")
        
        await remove_migration_record(migration.version)
        print(f"   ✅ Rolled back")
    
    print(f"\n✅ Rolled back to version {target_version}")


async def status() -> None:
    """Print migration status."""
    current = await get_current_version()
    
    print(f"\n📊 Neo4j Migration Status")
    print(f"Current version: {current}")
    print(f"\nMigrations:")
    
    for migration in MIGRATIONS:
        status_icon = "✅" if migration.version <= current else "⏳"
        print(f"  {status_icon} {migration.version}: {migration.name}")
        print(f"      {migration.description}")


# =============================================================================
# CLI Entry Point
# =============================================================================


async def main() -> None:
    """CLI entry point for migrations."""
    import sys
    
    await neo4j_driver.verify_connectivity()
    
    if len(sys.argv) < 2:
        await status()
        return
    
    command = sys.argv[1]
    
    if command == "migrate":
        target = int(sys.argv[2]) if len(sys.argv) > 2 else None
        await migrate(target)
    elif command == "rollback":
        target = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        await rollback(target)
    elif command == "status":
        await status()
    else:
        print(f"Unknown command: {command}")
        print("Usage: python -m src.db.neo4j_migrations [migrate|rollback|status] [version]")


if __name__ == "__main__":
    asyncio.run(main())
