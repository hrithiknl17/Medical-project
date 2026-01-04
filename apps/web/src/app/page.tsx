import { GraphVisualization } from '@/components/GraphVisualization';
import { Header } from '@/components/Header';
import { QueryInterface } from '@/components/QueryInterface';
import { RecentQueries } from '@/components/RecentQueries';

import styles from './page.module.css';

/**
 * Medical Knowledge Graph Q&A - Home Page
 * 
 * Main interface for querying the biomedical knowledge graph.
 * Features:
 * - Natural language query input
 * - Interactive graph visualization
 * - Citation-backed answers
 * - Query history
 */
export default function Home() {
    return (
        <main className={styles.main}>
            <Header />

            <div className={styles.container}>
                {/* Query Section */}
                <section className={styles.querySection}>
                    <div className={styles.heroText}>
                        <h1 className={styles.title}>
                            Medical Knowledge
                            <span className={styles.titleAccent}> Graph Q&A</span>
                        </h1>
                        <p className={styles.subtitle}>
                            Ask complex biomedical questions. Get answers backed by scientific literature
                            with full citation provenance and confidence scoring.
                        </p>
                    </div>

                    <QueryInterface />
                </section>

                {/* Graph Visualization Section */}
                <section className={styles.graphSection}>
                    <div className={styles.sectionHeader}>
                        <h2 className={styles.sectionTitle}>Knowledge Graph Explorer</h2>
                        <p className={styles.sectionDescription}>
                            Visualize relationships between diseases, drugs, and genes
                        </p>
                    </div>

                    <GraphVisualization />
                </section>

                {/* Recent Queries */}
                <section className={styles.historySection}>
                    <div className={styles.sectionHeader}>
                        <h2 className={styles.sectionTitle}>Recent Queries</h2>
                    </div>

                    <RecentQueries />
                </section>
            </div>

            {/* Footer */}
            <footer className={styles.footer}>
                <p>
                    Powered by PubMed abstracts • Entity extraction via Claude NER •
                    Graph database: Neo4j
                </p>
            </footer>
        </main>
    );
}
