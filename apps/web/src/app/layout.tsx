import type { Metadata } from 'next';

import { Providers } from './providers';

import './globals.css';

export const metadata: Metadata = {
    title: 'Medical Knowledge Graph Q&A',
    description:
        'Biomedical research assistant with knowledge graph visualization and provenance chains',
    keywords: ['medical', 'knowledge graph', 'biomedical', 'research', 'PubMed', 'NER'],
    authors: [{ name: 'MedGraph Team' }],
    openGraph: {
        title: 'Medical Knowledge Graph Q&A',
        description: 'Biomedical research assistant with knowledge graph visualization',
        type: 'website',
    },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
    return (
        <html lang="en">
            <head>
                {/* Google Fonts - Inter for modern typography */}
                <link rel="preconnect" href="https://fonts.googleapis.com" />
                <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
                <link
                    href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"
                    rel="stylesheet"
                />
            </head>
            <body>
                <Providers>{children}</Providers>
            </body>
        </html>
    );
}
