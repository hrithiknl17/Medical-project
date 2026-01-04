"""
LLM Service

Google Gemini integration for entity extraction and answer synthesis.
"""

import json
from typing import Any, Dict, List

import google.generativeai as genai

from src.config import settings


class LLMService:
    """
    Gemini LLM service for biomedical NER and synthesis.
    """
    
    def __init__(self) -> None:
        self._model: genai.GenerativeModel | None = None
        if settings.gemini_api_key:
            genai.configure(api_key=settings.gemini_api_key)
    
    @property
    def model(self) -> genai.GenerativeModel:
        if self._model is None:
            self._model = genai.GenerativeModel(
                model_name=settings.gemini_model,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=settings.gemini_max_tokens,
                    temperature=0.1,
                ),
            )
        return self._model
    
    async def extract_entities_from_question(
        self,
        question: str,
    ) -> List[Dict[str, str]]:
        """
        Extract biomedical entities from a natural language question.
        
        Uses few-shot prompting for NER.
        """
        prompt = """You are a biomedical NER system. Extract entities from the question.

Return a JSON array of entities with:
- name: the entity name as mentioned
- type: one of Disease, Drug, or Gene

Examples:
Q: "What drugs treat breast cancer?"
A: [{"name": "breast cancer", "type": "Disease"}]

Q: "Does metformin affect the AMPK gene?"
A: [{"name": "metformin", "type": "Drug"}, {"name": "AMPK", "type": "Gene"}]

Q: "What genes are associated with Type 2 diabetes?"
A: [{"name": "Type 2 diabetes", "type": "Disease"}]

Return ONLY valid JSON. No explanation.

Question: """ + question

        try:
            response = await self.model.generate_content_async(prompt)
            content = response.text.strip()
            
            # Handle potential markdown code blocks
            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1])
            
            entities = json.loads(content)
            return entities if isinstance(entities, list) else []
            
        except Exception as e:
            print(f"Entity extraction failed: {e}")
            return []
    
    async def extract_entities_from_abstract(
        self,
        abstract: str,
        pmid: str,
    ) -> Dict[str, Any]:
        """
        Extract entities and relationships from a PubMed abstract.
        
        Used during ingestion pipeline.
        """
        prompt = """You are a biomedical information extraction system.

Extract entities and relationships from the abstract. Return JSON:
{
  "entities": [
    {"name": "...", "type": "Disease/Drug/Gene", "confidence": 0.9}
  ],
  "relationships": [
    {"source": "...", "source_type": "...", "target": "...", "target_type": "...", "relation": "TREATS/ASSOCIATES_WITH/TARGETS", "confidence": 0.9, "evidence": "sentence from abstract"}
  ]
}

Relationship types:
- TREATS: Drug treats Disease
- ASSOCIATES_WITH: Gene associated with Disease
- TARGETS: Drug targets Gene

Return ONLY valid JSON.

PMID: """ + pmid + """

Abstract:
""" + abstract

        try:
            response = await self.model.generate_content_async(prompt)
            content = response.text.strip()
            
            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1])
            
            return json.loads(content)
            
        except Exception as e:
            print(f"Abstract extraction failed for {pmid}: {e}")
            return {"entities": [], "relationships": []}
    
    async def synthesize_answer(
        self,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Synthesize a natural language answer from graph context.
        
        Includes inline citations [PMID: xxxxxxxx].
        """
        entities = context.get("entities", [])
        relationships = context.get("relationships", [])
        pmids = context.get("pmids", [])
        question = context.get("question", "")
        
        # Build context string
        entity_str = "\n".join([
            f"- {e['name']} ({e['type']})"
            for e in entities[:15]
        ])
        
        rel_str = "\n".join([
            f"- {r['source']} --[{r['type']}]--> {r['target']} (confidence: {r.get('confidence', 'N/A')})"
            for r in relationships[:20]
        ])
        
        pmid_str = ", ".join(pmids[:10])
        
        prompt = f"""You are a biomedical research assistant. Answer questions using the provided knowledge graph context.

Rules:
1. Base your answer ONLY on the provided entities and relationships
2. Include inline citations like [PMID: 12345678] for claims
3. Be concise but comprehensive
4. Acknowledge uncertainty if evidence is limited
5. Note any conflicting information

Question: {question}

Entities found:
{entity_str or "None found"}

Relationships found:
{rel_str or "None found"}

Supporting PMIDs: {pmid_str or "None"}

Provide a comprehensive answer based on this evidence."""

        try:
            response = await self.model.generate_content_async(prompt)
            answer = response.text.strip()
            
            # Estimate tokens (Gemini doesn't always return usage in async)
            tokens_used = len(prompt.split()) + len(answer.split()) * 2
            
            # Detect conflicts (simplified)
            has_conflicts = "conflict" in answer.lower() or "contradictory" in answer.lower()
            
            return {
                "answer": answer,
                "confidence": 0.8 if relationships else 0.5,
                "has_conflicts": has_conflicts,
                "tokens_used": tokens_used,
            }
            
        except Exception as e:
            print(f"Synthesis failed: {e}")
            return {
                "answer": "I was unable to synthesize an answer. Please try again.",
                "confidence": 0.0,
                "has_conflicts": False,
                "tokens_used": 0,
            }


# Global LLM service instance
llm_service = LLMService()
