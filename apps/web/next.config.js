/** @type {import('next').NextConfig} */
const nextConfig = {
    // Enable React strict mode for catching potential problems
    reactStrictMode: true,

    // Transpile the shared types package
    transpilePackages: ['@medgraph/types'],

    // Environment variables exposed to the client
    env: {
        NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
        NEXT_PUBLIC_WS_URL: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000',
    },

    // Image optimization configuration
    images: {
        domains: [],
        formats: ['image/avif', 'image/webp'],
    },

    // Headers for security
    async headers() {
        return [
            {
                source: '/:path*',
                headers: [
                    {
                        key: 'X-Frame-Options',
                        value: 'DENY',
                    },
                    {
                        key: 'X-Content-Type-Options',
                        value: 'nosniff',
                    },
                    {
                        key: 'Referrer-Policy',
                        value: 'strict-origin-when-cross-origin',
                    },
                ],
            },
        ];
    },

    // API proxy for development (avoid CORS issues)
    async rewrites() {
        return [
            {
                source: '/api/:path*',
                destination: `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/:path*`,
            },
        ];
    },

    // Webpack configuration for D3 and Cytoscape
    webpack: (config, { isServer }) => {
        // Ensure D3 modules are properly bundled
        config.resolve.alias = {
            ...config.resolve.alias,
            'd3-selection': 'd3-selection',
        };

        // Handle canvas for Cytoscape (server-side only issue)
        if (isServer) {
            config.externals = [...config.externals, 'canvas'];
        }

        return config;
    },

    // Experimental features
    experimental: {
        // Enable optimized package imports
        optimizePackageImports: ['d3', 'cytoscape', '@tanstack/react-query'],
    },
};

module.exports = nextConfig;
