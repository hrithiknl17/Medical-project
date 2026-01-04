'use client';

import { useState, useCallback, FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import toast from 'react-hot-toast';

import type { QueryRequest, QueryResponse } from '@medgraph/types';
import { api } from '@/lib/api';

import styles from './QueryInterface.module.css';

/**
 * Natural Language Query Interface
 * 
 * Allows users to ask complex biomedical questions.
 * Features:
 * - Natural language input
 * - Real-time query status
 * - Answer with inline citations
 * - Confidence scoring
 */
export function QueryInterface() {
    const [question, setQuestion] = useState('');
    const [answer, setAnswer] = useState<QueryResponse | null>(null);

    // Query mutation
    const queryMutation = useMutation({
        mutationFn: async (request: QueryRequest) => {
            return api.query(request);
        },
        onSuccess: (data) => {
            setAnswer(data);
            toast.success('Query completed!');
        },
        onError: (error: Error) => {
            toast.error(`Query failed: ${error.message}`);
        },
    });

    // Handle form submission
    const handleSubmit = useCallback(
        (e: FormEvent) => {
            e.preventDefault();
            if (!question.trim()) return;

            queryMutation.mutate({
                question: question.trim(),
                maxHops: 3,
                includeGraph: true,
                explainReasoning: true,
            });
        },
        [question, queryMutation]
    );

    // Example questions
    const exampleQuestions = [
        'What genes are associated with diseases treated by metformin?',
        'Which drugs target the EGFR gene in lung cancer?',
        'What is the relationship between BRCA1 and breast cancer treatment?',
        'List drugs that treat Type 2 diabetes and their gene targets',
    ];

    return (
        <div className={styles.container}>
            {/* Query Input */}
            <form onSubmit={handleSubmit} className={styles.form}>
                <div className={styles.inputWrapper}>
                    <input
                        type="text"
                        value={question}
                        onChange={(e) => setQuestion(e.target.value)}
                        placeholder="Ask a biomedical question..."
                        className={styles.input}
                        disabled={queryMutation.isPending}
                    />
                    <button
                        type="submit"
                        className={styles.submitButton}
                        disabled={!question.trim() || queryMutation.isPending}
                    >
                        {queryMutation.isPending ? (
                            <span className={styles.spinner} />
                        ) : (
                            <svg
                                xmlns="http://www.w3.org/2000/svg"
                                width="20"
                                height="20"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="2"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                            >
                                <line x1="22" y1="2" x2="11" y2="13" />
                                <polygon points="22 2 15 22 11 13 2 9 22 2" />
                            </svg>
                        )}
                    </button>
                </div>
            </form>

            {/* Example Questions */}
            <div className={styles.examples}>
                <span className={styles.examplesLabel}>Try:</span>
                {exampleQuestions.map((q, i) => (
                    <button
                        key={i}
                        onClick={() => setQuestion(q)}
                        className={styles.exampleButton}
                        disabled={queryMutation.isPending}
                    >
                        {q.length > 50 ? q.slice(0, 50) + '...' : q}
                    </button>
                ))}
            </div>

            {/* Loading State */}
            {queryMutation.isPending && (
                <div className={styles.loadingCard}>
                    <div className={styles.loadingContent}>
                        <span className={styles.loadingSpinner} />
                        <div className={styles.loadingText}>
                            <strong>Traversing knowledge graph...</strong>
                            <span>Analyzing entities and relationships</span>
                        </div>
                    </div>
                </div>
            )}

            {/* Answer */}
            {answer && !queryMutation.isPending && (
                <div className={styles.answerCard}>
                    <div className={styles.answerHeader}>
                        <h3>Answer</h3>
                        <div className={styles.answerMeta}>
                            <span className={styles.confidence}>
                                Confidence: {(answer.confidence * 100).toFixed(0)}%
                            </span>
                            <span className={styles.citations}>
                                {answer.citations.length} citations
                            </span>
                            {answer.hasConflicts && (
                                <span className={styles.conflicts}>⚠️ Contains conflicts</span>
                            )}
                        </div>
                    </div>

                    <div className={styles.answerText}>
                        {answer.answer}
                    </div>

                    {/* Citations */}
                    {answer.citations.length > 0 && (
                        <div className={styles.citationsSection}>
                            <h4>Sources</h4>
                            <div className={styles.citationsList}>
                                {answer.citations.map((citation, i) => (
                                    <a
                                        key={i}
                                        href={citation.url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className={styles.citation}
                                    >
                                        <span className={styles.citationPmid}>
                                            [PMID: {citation.pmid}]
                                        </span>
                                        <span className={styles.citationTitle}>
                                            {citation.title.length > 80
                                                ? citation.title.slice(0, 80) + '...'
                                                : citation.title}
                                        </span>
                                        <span className={styles.citationScore}>
                                            Relevance: {(citation.relevanceScore * 100).toFixed(0)}%
                                        </span>
                                    </a>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Reasoning Steps */}
                    {answer.reasoning && answer.reasoning.length > 0 && (
                        <div className={styles.reasoningSection}>
                            <h4>Reasoning Path</h4>
                            <div className={styles.reasoningSteps}>
                                {answer.reasoning.map((step, i) => (
                                    <div key={i} className={styles.reasoningStep}>
                                        <span className={styles.stepNumber}>{step.step}</span>
                                        <div className={styles.stepContent}>
                                            <p>{step.description}</p>
                                            {step.cypherQuery && (
                                                <code className={styles.cypherQuery}>
                                                    {step.cypherQuery}
                                                </code>
                                            )}
                                            <span className={styles.stepDuration}>
                                                {step.durationMs.toFixed(0)}ms
                                            </span>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Metrics */}
                    <div className={styles.metrics}>
                        <span>
                            Total: {answer.metrics.totalDurationMs.toFixed(0)}ms
                        </span>
                        <span>
                            Graph: {answer.metrics.graphTraversalMs.toFixed(0)}ms
                        </span>
                        <span>
                            LLM: {answer.metrics.llmSynthesisMs.toFixed(0)}ms
                        </span>
                        <span>
                            Tokens: {answer.metrics.tokensUsed}
                        </span>
                    </div>
                </div>
            )}
        </div>
    );
}
