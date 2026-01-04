# Medical Knowledge Graph Q&A System

A production-ready biomedical research assistant with Neo4j knowledge graph, multi-hop reasoning, and citation-backed answers.

## 🏗 Architecture

```
medgraph-qa/
├── apps/
│   ├── web/          # Next.js 14 frontend with D3.js graph visualization
│   ├── api/          # FastAPI backend with Neo4j driver
│   └── worker/       # BullMQ worker for background ingestion
├── packages/
│   └── types/        # Shared TypeScript & Python types
├── docker-compose.yml # Neo4j, PostgreSQL, Redis
└── turbo.json        # Turborepo configuration
```

## 🚀 Quick Start

### Prerequisites

- Node.js 20+
- Python 3.11+
- Docker & Docker Compose
- Poetry (for Python packages)

### Setup

1. **Clone and install dependencies:**

```bash
# Install Node.js dependencies
npm install

# Install Python dependencies
cd apps/api && poetry install && cd ../..
```

2. **Start infrastructure:**

```bash
# Start Neo4j, PostgreSQL, and Redis
docker-compose up -d

# Wait for services to be healthy
docker-compose ps
```

3. **Configure environment:**

```bash
# Copy environment template
cp .env.example .env

# Edit with your API keys
# - GEMINI_API_KEY: Required for NER and synthesis (free at aistudio.google.com)
# - PUBMED_API_KEY: Recommended for higher rate limits
# - COHERE_API_KEY: Optional for citation reranking
```

4. **Run database migrations:**

```bash
# PostgreSQL migrations
npm run db:migrate

# Neo4j schema migrations
npm run neo4j:migrate
```

5. **Start development servers:**

```bash
# Start all apps with Turborepo
npm run dev
```

- **Frontend:** http://localhost:3000
- **API Docs:** http://localhost:8000/docs
- **Neo4j Browser:** http://localhost:7474

## 📡 API Overview

### Query Knowledge Graph

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What genes are associated with diseases treated by metformin?",
    "max_hops": 3,
    "include_graph": true
  }'
```

### Trigger Paper Ingestion

```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "query": "breast cancer treatment",
    "max_papers": 100
  }'
```

### Export Subgraph

```bash
curl "http://localhost:8000/graph?entity_names=metformin,BRCA1&hops=2"
```

## 🧬 Entity Types

- **Disease**: Medical conditions with ICD-10 codes
- **Drug**: Pharmaceuticals with approval status
- **Gene**: Genes with symbols and chromosomal locations

## 🔗 Relationship Types

| Relationship | Source | Target | Example |
|-------------|--------|--------|---------|
| TREATS | Drug | Disease | Metformin → Type 2 Diabetes |
| ASSOCIATES_WITH | Gene | Disease | BRCA1 → Breast Cancer |
| TARGETS | Drug | Gene | Tamoxifen → ESR1 |
| INTERACTS_WITH | Drug | Drug | Drug-drug interactions |
| REGULATES | Gene | Gene | Regulatory relationships |

## 🔬 Features

### Multi-hop Reasoning
Traverse the knowledge graph to answer complex queries like "What genes are associated with diseases treated by metformin?" by:
1. Finding drugs matching "metformin"
2. Expanding to diseases via TREATS relationships
3. Expanding to genes via ASSOCIATES_WITH relationships
4. Synthesizing answer with Gemini

### Citation Tracking
Every fact in the knowledge graph links back to source papers:
- Evidence PMIDs stored on relationships
- Confidence scores aggregated from multiple papers
- Inline citations in generated answers [PMID: 12345678]

### Confidence Scoring
- Relationship confidence based on extraction model certainty
- Aggregated across multiple papers mentioning same relationship
- Conflict detection when papers disagree

## 📊 Evaluation Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| Entity Extraction F1 | > 0.90 | BC5CDR benchmark |
| Relationship Precision | > 0.85 | Manual annotation |
| Multi-hop Accuracy | > 80% | 100 biomedical questions |
| Citation Recall | > 95% | Claims with supporting PMID |
| Query Latency (p95) | < 5s | 3-hop traversal + synthesis |

## 🛠 Development

### Linting

```bash
# JavaScript/TypeScript
npm run lint

# Python
cd apps/api && poetry run ruff check . && poetry run mypy .
```

### Testing

```bash
# Run all tests
npm run test

# Python tests with coverage
cd apps/api && poetry run pytest --cov
```

### Building

```bash
# Build all packages
npm run build
```

## 📝 License

MIT
