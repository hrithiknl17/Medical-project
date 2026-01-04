'use client';

import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';

import styles from './RecentQueries.module.css';

/**
 * Recent Queries Component
 * 
 * Shows the user's recent query history.
 */
export function RecentQueries() {
    // Fetch recent queries (would be from API in real implementation)
    const { data: sessions, isLoading } = useQuery({
        queryKey: ['sessions'],
        queryFn: () => api.getSessions(),
        // Use placeholder data for now
        placeholderData: [],
    });

    // Placeholder queries for demo
    const placeholderQueries = [
        {
            id: '1',
            question: 'What drugs target BRCA1 gene mutations?',
            citations: 12,
            timestamp: new Date(Date.now() - 3600000),
        },
        {
            id: '2',
            question: 'List genes associated with Type 2 diabetes',
            citations: 28,
            timestamp: new Date(Date.now() - 7200000),
        },
        {
            id: '3',
            question: 'How does metformin affect AMPK signaling?',
            citations: 15,
            timestamp: new Date(Date.now() - 86400000),
        },
    ];

    const queries = sessions?.length ? sessions : placeholderQueries;

    if (isLoading) {
        return (
            <div className={styles.container}>
                <div className={styles.loading}>
                    <span className={styles.loadingSpinner} />
                    <span>Loading history...</span>
                </div>
            </div>
        );
    }

    return (
        <div className={styles.container}>
            <div className={styles.grid}>
                {queries.map((query) => (
                    <div key={query.id} className={styles.card}>
                        <p className={styles.question}>{query.question}</p>
                        <div className={styles.meta}>
                            <span className={styles.citations}>
                                {query.citations} citations
                            </span>
                            <span className={styles.timestamp}>
                                {formatTime(query.timestamp)}
                            </span>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}

/**
 * Format timestamp to relative time
 */
function formatTime(date: Date): string {
    const now = new Date();
    const diff = now.getTime() - date.getTime();

    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);

    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    return `${days}d ago`;
}
