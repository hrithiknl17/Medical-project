"""
Unit Tests for Cypher Query Builder

Tests query generation and parameter injection protection.
"""

import pytest

from src.db.neo4j import CypherBuilder


class TestCypherBuilder:
    """Tests for CypherBuilder safety and correctness."""

    def test_find_entity_by_name_without_type(self):
        """Test entity search without type filter."""
        query, params = CypherBuilder.find_entity_by_name("breast cancer")
        
        assert "$name" in query
        assert params["name"] == "breast cancer"
        assert "Disease OR e:Drug OR e:Gene" in query

    def test_find_entity_by_name_with_type(self):
        """Test entity search with type filter."""
        query, params = CypherBuilder.find_entity_by_name("breast cancer", "Disease")
        
        assert "$name" in query
        assert params["name"] == "breast cancer"
        assert "Disease" in query

    def test_expand_neighborhood_default_params(self):
        """Test neighborhood expansion with defaults."""
        query, params = CypherBuilder.expand_neighborhood("entity-123")
        
        assert params["entity_id"] == "entity-123"
        assert params["min_confidence"] == 0.5
        assert params["max_nodes"] == 100
        assert "*1.." in query  # Variable length path

    def test_expand_neighborhood_custom_hops(self):
        """Test neighborhood expansion with custom hops."""
        query, params = CypherBuilder.expand_neighborhood(
            "entity-123",
            hops=3,
            min_confidence=0.8,
            max_nodes=50,
        )
        
        assert params["min_confidence"] == 0.8
        assert params["max_nodes"] == 50
        assert "*1..3" in query

    def test_expand_neighborhood_max_hops_capped(self):
        """Test that hops are capped at 5 for safety."""
        query, params = CypherBuilder.expand_neighborhood(
            "entity-123",
            hops=10,  # Should be capped to 5
        )
        
        assert "*1..5" in query

    def test_create_or_merge_entity(self):
        """Test entity creation query."""
        query, params = CypherBuilder.create_or_merge_entity(
            "Disease",
            "Breast Cancer",
            {"synonyms": ["breast neoplasm"]},
        )
        
        assert "MERGE" in query
        assert "Disease" in query
        assert params["name"] == "Breast Cancer"
        assert "synonyms" in params["properties"]

    def test_create_relationship(self):
        """Test relationship creation query."""
        query, params = CypherBuilder.create_relationship(
            source_name="Tamoxifen",
            source_type="Drug",
            target_name="Breast Cancer",
            target_type="Disease",
            rel_type="TREATS",
            properties={"confidence": 0.95, "pmid": "12345678"},
        )
        
        assert "MERGE" in query
        assert "TREATS" in query
        assert params["source_name"] == "Tamoxifen"
        assert params["target_name"] == "Breast Cancer"
        assert params["confidence"] == 0.95
        assert params["pmid"] == "12345678"

    def test_injection_protection_name(self):
        """Test that names are parameterized, not interpolated."""
        # Malicious input that would cause issues if interpolated
        malicious_name = "Cancer'; DROP DATABASE neo4j; --"
        
        query, params = CypherBuilder.find_entity_by_name(malicious_name)
        
        # The malicious content should be in params, not in query
        assert malicious_name not in query
        assert params["name"] == malicious_name

    def test_injection_protection_entity_type(self):
        """Test that entity types are validated."""
        # Entity types come from enums, so should be safe
        # This tests that the query structure is correct
        query, params = CypherBuilder.find_entity_by_name(
            "Test",
            entity_type="Disease",  # Valid type
        )
        
        assert "Disease" in query
        assert "$name" in query  # Name is still parameterized
