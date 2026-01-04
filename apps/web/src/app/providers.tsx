'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import { useState, type ReactNode } from 'react';
import { Toaster } from 'react-hot-toast';

/**
 * Application-wide providers wrapper
 * Sets up React Query for data fetching and caching
 */
export function Providers({ children }: { children: ReactNode }) {
    // Create a new QueryClient for each user session
    // This ensures no data is shared between users in SSR
    const [queryClient] = useState(
        () =>
            new QueryClient({
                defaultOptions: {
                    queries: {
                        // Stale time: how long until data is considered stale
                        staleTime: 60 * 1000, // 1 minute

                        // Cache time: how long unused data stays in cache
                        gcTime: 5 * 60 * 1000, // 5 minutes

                        // Retry failed queries
                        retry: 3,
                        retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),

                        // Don't refetch on window focus by default (can override per query)
                        refetchOnWindowFocus: false,
                    },
                    mutations: {
                        // Retry mutations once
                        retry: 1,
                    },
                },
            })
    );

    return (
        <QueryClientProvider client={queryClient}>
            {children}

            {/* Toast notifications */}
            <Toaster
                position="bottom-right"
                toastOptions={{
                    duration: 4000,
                    style: {
                        background: 'var(--color-bg-elevated)',
                        color: 'var(--color-text-primary)',
                        border: '1px solid var(--color-border-primary)',
                        borderRadius: 'var(--radius-lg)',
                        fontSize: 'var(--font-size-sm)',
                    },
                    success: {
                        iconTheme: {
                            primary: 'var(--color-accent-success)',
                            secondary: 'var(--color-bg-elevated)',
                        },
                    },
                    error: {
                        iconTheme: {
                            primary: 'var(--color-accent-error)',
                            secondary: 'var(--color-bg-elevated)',
                        },
                    },
                }}
            />

            {/* React Query Devtools - only in development */}
            <ReactQueryDevtools initialIsOpen={false} />
        </QueryClientProvider>
    );
}
