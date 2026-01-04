"""
PubMed API Client

Fetches papers and abstracts from NCBI PubMed E-utilities.
"""

import asyncio
import hashlib
from typing import Any, Dict, List, Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import settings


class PubMedClient:
    """
    Async PubMed API client.
    
    Uses E-utilities API with rate limiting.
    """
    
    BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    
    def __init__(self) -> None:
        self._client: Optional[httpx.AsyncClient] = None
        self._semaphore = asyncio.Semaphore(settings.pubmed_requests_per_second)
    
    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client
    
    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
    
    def _get_params(self) -> Dict[str, str]:
        """Get common API parameters."""
        params = {"retmode": "json"}
        if settings.pubmed_api_key:
            params["api_key"] = settings.pubmed_api_key
        if settings.pubmed_email:
            params["email"] = settings.pubmed_email
        return params
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def search(
        self,
        query: str,
        max_results: int = 100,
    ) -> Dict[str, Any]:
        """
        Search PubMed for papers matching a query.
        
        Returns list of PMIDs.
        """
        async with self._semaphore:
            params = {
                **self._get_params(),
                "db": "pubmed",
                "term": query,
                "retmax": min(max_results, 10000),
                "sort": "relevance",
            }
            
            response = await self.client.get(
                f"{self.BASE_URL}/esearch.fcgi",
                params=params,
            )
            response.raise_for_status()
            
            data = response.json()
            result = data.get("esearchresult", {})
            
            return {
                "pmids": result.get("idlist", []),
                "count": int(result.get("count", 0)),
                "query": query,
            }
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def fetch_abstracts(
        self,
        pmids: List[str],
    ) -> List[Dict[str, Any]]:
        """
        Fetch abstracts for a list of PMIDs.
        
        Batches requests to avoid rate limiting.
        """
        if not pmids:
            return []
        
        papers = []
        batch_size = 200  # PubMed allows up to 200 per request
        
        for i in range(0, len(pmids), batch_size):
            batch = pmids[i:i + batch_size]
            batch_papers = await self._fetch_batch(batch)
            papers.extend(batch_papers)
            
            # Rate limiting between batches
            if i + batch_size < len(pmids):
                await asyncio.sleep(0.1)
        
        return papers
    
    async def _fetch_batch(
        self,
        pmids: List[str],
    ) -> List[Dict[str, Any]]:
        """Fetch a batch of abstracts."""
        async with self._semaphore:
            params = {
                **self._get_params(),
                "db": "pubmed",
                "id": ",".join(pmids),
                "rettype": "abstract",
            }
            
            # Use XML format for full abstract content
            params["retmode"] = "xml"
            
            response = await self.client.get(
                f"{self.BASE_URL}/efetch.fcgi",
                params=params,
            )
            response.raise_for_status()
            
            # Parse XML response
            return self._parse_xml_response(response.text)
    
    def _parse_xml_response(self, xml_content: str) -> List[Dict[str, Any]]:
        """Parse PubMed XML response into paper objects."""
        import xml.etree.ElementTree as ET
        
        papers = []
        
        try:
            root = ET.fromstring(xml_content)
            
            for article in root.findall(".//PubmedArticle"):
                try:
                    paper = self._parse_article(article)
                    if paper:
                        papers.append(paper)
                except Exception as e:
                    print(f"Failed to parse article: {e}")
                    continue
                    
        except ET.ParseError as e:
            print(f"XML parse error: {e}")
        
        return papers
    
    def _parse_article(self, article) -> Optional[Dict[str, Any]]:
        """Parse a single PubMed article from XML."""
        medline = article.find(".//MedlineCitation")
        if medline is None:
            return None
        
        # PMID
        pmid_elem = medline.find(".//PMID")
        pmid = pmid_elem.text if pmid_elem is not None else None
        if not pmid:
            return None
        
        # Article info
        article_elem = medline.find(".//Article")
        if article_elem is None:
            return None
        
        # Title
        title_elem = article_elem.find(".//ArticleTitle")
        title = title_elem.text if title_elem is not None else ""
        
        # Abstract
        abstract_parts = []
        abstract_elem = article_elem.find(".//Abstract")
        if abstract_elem is not None:
            for text_elem in abstract_elem.findall(".//AbstractText"):
                if text_elem.text:
                    label = text_elem.get("Label", "")
                    text = f"{label}: {text_elem.text}" if label else text_elem.text
                    abstract_parts.append(text)
        abstract = " ".join(abstract_parts)
        
        # Authors
        authors = []
        for author in article_elem.findall(".//Author"):
            lastname = author.find("LastName")
            firstname = author.find("ForeName")
            if lastname is not None:
                name = lastname.text
                if firstname is not None:
                    name = f"{firstname.text} {name}"
                authors.append(name)
        
        # Journal
        journal_elem = article_elem.find(".//Journal/Title")
        journal = journal_elem.text if journal_elem is not None else ""
        
        # Publication date
        pub_date = ""
        date_elem = article_elem.find(".//ArticleDate")
        if date_elem is None:
            date_elem = article_elem.find(".//PubDate")
        if date_elem is not None:
            year = date_elem.find("Year")
            month = date_elem.find("Month")
            day = date_elem.find("Day")
            parts = []
            if year is not None:
                parts.append(year.text)
            if month is not None:
                parts.append(month.text.zfill(2) if month.text.isdigit() else "01")
            if day is not None:
                parts.append(day.text.zfill(2))
            pub_date = "-".join(parts) if parts else ""
        
        # DOI
        doi = None
        for id_elem in article.findall(".//ArticleId"):
            if id_elem.get("IdType") == "doi":
                doi = id_elem.text
                break
        
        # MeSH terms
        mesh_terms = []
        for mesh in medline.findall(".//MeshHeading/DescriptorName"):
            if mesh.text:
                mesh_terms.append(mesh.text)
        
        # Keywords
        keywords = []
        for kw in medline.findall(".//Keyword"):
            if kw.text:
                keywords.append(kw.text)
        
        # Abstract hash for idempotency
        abstract_hash = hashlib.sha256(abstract.encode()).hexdigest()
        
        return {
            "pmid": pmid,
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "journal": journal,
            "publication_date": pub_date,
            "doi": doi,
            "mesh_terms": mesh_terms,
            "keywords": keywords,
            "abstract_hash": abstract_hash,
        }


# Global PubMed client instance
pubmed_client = PubMedClient()
