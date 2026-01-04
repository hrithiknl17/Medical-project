"""
Unit Tests for Entity Extraction

Tests NER extraction from questions and abstracts using Gemini.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.services.llm import LLMService


class TestEntityExtraction:
    """Tests for LLM-based entity extraction."""

    @pytest.fixture
    def llm_service(self):
        """Create LLM service instance."""
        return LLMService()

    @pytest.mark.asyncio
    async def test_extract_entities_simple_question(self, llm_service):
        """Test entity extraction from simple question."""
        mock_response = MagicMock()
        mock_response.text = '[{"name": "breast cancer", "type": "Disease"}]'
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            entities = await llm_service.extract_entities_from_question(
                "What drugs treat breast cancer?"
            )
            
            assert len(entities) == 1
            assert entities[0]["name"] == "breast cancer"
            assert entities[0]["type"] == "Disease"

    @pytest.mark.asyncio
    async def test_extract_entities_multiple(self, llm_service):
        """Test extraction of multiple entities."""
        mock_response = MagicMock()
        mock_response.text = '''[
            {"name": "metformin", "type": "Drug"},
            {"name": "AMPK", "type": "Gene"}
        ]'''
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            entities = await llm_service.extract_entities_from_question(
                "Does metformin affect the AMPK gene?"
            )
            
            assert len(entities) == 2
            assert any(e["name"] == "metformin" for e in entities)
            assert any(e["name"] == "AMPK" for e in entities)

    @pytest.mark.asyncio
    async def test_extract_entities_handles_markdown(self, llm_service):
        """Test handling of markdown code blocks in response."""
        mock_response = MagicMock()
        mock_response.text = '```json\n[{"name": "BRCA1", "type": "Gene"}]\n```'
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            entities = await llm_service.extract_entities_from_question(
                "What diseases are associated with BRCA1?"
            )
            
            assert len(entities) == 1
            assert entities[0]["name"] == "BRCA1"

    @pytest.mark.asyncio
    async def test_extract_entities_handles_error(self, llm_service):
        """Test graceful handling of extraction errors."""
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(side_effect=Exception("API Error"))
            
            entities = await llm_service.extract_entities_from_question("Test query")
            
            assert entities == []

    @pytest.mark.asyncio
    async def test_extract_from_abstract(self, llm_service):
        """Test extraction from abstract."""
        mock_response = MagicMock()
        mock_response.text = '''{
            "entities": [
                {"name": "BRCA1", "type": "Gene", "confidence": 0.95}
            ],
            "relationships": [
                {
                    "source": "BRCA1",
                    "source_type": "Gene",
                    "target": "breast cancer",
                    "target_type": "Disease",
                    "relation": "ASSOCIATES_WITH",
                    "confidence": 0.9
                }
            ]
        }'''
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            result = await llm_service.extract_entities_from_abstract(
                "BRCA1 mutations are found in breast cancer patients.",
                "12345678",
            )
            
            assert len(result["entities"]) == 1
            assert len(result["relationships"]) == 1
            assert result["relationships"][0]["relation"] == "ASSOCIATES_WITH"


class TestAnswerSynthesis:
    """Tests for answer synthesis."""

    @pytest.fixture
    def llm_service(self):
        return LLMService()

    @pytest.mark.asyncio
    async def test_synthesize_answer(self, llm_service):
        """Test answer synthesis with context."""
        mock_response = MagicMock()
        mock_response.text = "BRCA1 is associated with breast cancer [PMID: 12345678]."
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            result = await llm_service.synthesize_answer({
                "question": "What genes are associated with breast cancer?",
                "entities": [{"name": "BRCA1", "type": "Gene"}],
                "relationships": [
                    {"source": "BRCA1", "target": "breast cancer", "type": "ASSOCIATES_WITH"}
                ],
                "pmids": ["12345678"],
            })
            
            assert "BRCA1" in result["answer"]
            assert result["tokens_used"] > 0

    @pytest.mark.asyncio
    async def test_synthesize_detects_conflicts(self, llm_service):
        """Test conflict detection in synthesis."""
        mock_response = MagicMock()
        mock_response.text = "There is conflicting evidence about this relationship."
        
        with patch.object(llm_service, 'model') as mock_model:
            mock_model.generate_content_async = AsyncMock(return_value=mock_response)
            
            result = await llm_service.synthesize_answer({
                "question": "Test question",
                "entities": [],
                "relationships": [],
                "pmids": [],
            })
            
            assert result["has_conflicts"] is True
