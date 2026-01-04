"""
Locust Load Testing Script

Performance testing for the Medical Knowledge Graph API.

Usage:
    locust -f tests/load/locustfile.py --host=http://localhost:8000
"""

import random
import json
from locust import HttpUser, task, between, events


# Sample questions for load testing
SAMPLE_QUESTIONS = [
    "What drugs treat breast cancer?",
    "What genes are associated with Type 2 diabetes?",
    "How does metformin affect AMPK signaling?",
    "What are the side effects of tamoxifen?",
    "Which drugs target BRCA1?",
    "What diseases are associated with the TP53 gene?",
    "What is the relationship between HER2 and trastuzumab?",
    "List treatments for triple-negative breast cancer",
    "What genes are involved in drug resistance?",
    "How do CDK4/6 inhibitors work in breast cancer?",
]

# Sample entities for graph queries
SAMPLE_ENTITIES = [
    "breast cancer",
    "metformin",
    "BRCA1",
    "tamoxifen",
    "HER2",
    "TP53",
    "diabetes",
    "trastuzumab",
    "PARP",
    "olaparib",
]


class MedGraphUser(HttpUser):
    """Simulated user for load testing."""
    
    wait_time = between(1, 3)  # Wait 1-3 seconds between tasks
    
    @task(5)
    def query_knowledge_graph(self):
        """Test the main query endpoint (most common operation)."""
        question = random.choice(SAMPLE_QUESTIONS)
        
        with self.client.post(
            "/query",
            json={
                "question": question,
                "max_hops": random.randint(1, 3),
                "include_graph": random.random() < 0.3,  # 30% include graph
                "explain_reasoning": random.random() < 0.1,  # 10% include reasoning
            },
            name="/query",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                data = response.json()
                if "answer" not in data:
                    response.failure("No answer in response")
            elif response.status_code == 429:
                response.failure("Rate limited")
            else:
                response.failure(f"Status {response.status_code}")

    @task(2)
    def export_graph(self):
        """Test graph export endpoint."""
        entity = random.choice(SAMPLE_ENTITIES)
        
        with self.client.get(
            f"/graph?entity_names={entity}&hops=2&max_nodes=50",
            name="/graph",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                data = response.json()
                if "nodes" not in data:
                    response.failure("No nodes in response")
            else:
                response.failure(f"Status {response.status_code}")

    @task(2)
    def search_entities(self):
        """Test entity search endpoint."""
        query = random.choice(SAMPLE_ENTITIES)[:5]  # Use prefix
        
        with self.client.get(
            f"/graph/entities/search?query={query}&limit=10",
            name="/graph/entities/search",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                data = response.json()
                if "entities" not in data:
                    response.failure("No entities in response")
            else:
                response.failure(f"Status {response.status_code}")

    @task(1)
    def health_check(self):
        """Test health endpoint (lightweight)."""
        self.client.get("/health", name="/health")

    @task(1)
    def get_paper(self):
        """Test paper retrieval."""
        pmid = str(random.randint(30000000, 35000000))  # Random PMID
        
        with self.client.get(
            f"/papers/{pmid}",
            name="/papers/{pmid}",
            catch_response=True,
        ) as response:
            # 404 is acceptable for random PMIDs
            if response.status_code in [200, 404]:
                response.success()
            else:
                response.failure(f"Status {response.status_code}")


class IngestionUser(HttpUser):
    """Simulated user for ingestion testing (lighter load)."""
    
    wait_time = between(5, 10)  # Ingestion is expensive, wait longer
    weight = 1  # Less frequent than query users
    
    @task
    def trigger_ingestion(self):
        """Test ingestion trigger."""
        with self.client.post(
            "/ingest",
            json={
                "query": "breast cancer treatment",
                "max_papers": 10,
            },
            name="/ingest",
            catch_response=True,
        ) as response:
            if response.status_code in [200, 202]:
                data = response.json()
                if "job_id" in data:
                    # Poll job status a few times
                    job_id = data["job_id"]
                    for _ in range(3):
                        self.client.get(
                            f"/ingest/{job_id}",
                            name="/ingest/{job_id}",
                        )
            else:
                response.failure(f"Status {response.status_code}")


# Custom event handlers for reporting
@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Log when test starts."""
    print("🚀 Load test starting...")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Log when test stops."""
    print("🛑 Load test completed")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """Generate summary report."""
    stats = environment.runner.stats
    
    print("\n📊 Load Test Summary")
    print("=" * 50)
    print(f"Total requests: {stats.total.num_requests}")
    print(f"Failures: {stats.total.num_failures}")
    print(f"Avg response time: {stats.total.avg_response_time:.2f}ms")
    print(f"Requests/sec: {stats.total.total_rps:.2f}")
    
    if stats.total.num_failures > 0:
        failure_rate = (stats.total.num_failures / stats.total.num_requests) * 100
        if failure_rate > 5:
            print(f"⚠️ High failure rate: {failure_rate:.1f}%")
