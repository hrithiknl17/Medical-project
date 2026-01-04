# Medical Knowledge Graph Worker Dockerfile

FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package.json package-lock.json ./
COPY apps/worker/package.json ./apps/worker/
COPY packages/types/package.json ./packages/types/

# Install dependencies
RUN npm ci

# Copy source
COPY apps/worker ./apps/worker
COPY packages/types ./packages/types
COPY tsconfig.json ./

# Build
RUN npm run build --workspace=@medgraph/types
RUN npm run build --workspace=@medgraph/worker

# Production stage
FROM node:20-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production

# Non-root user
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 worker

# Copy built files
COPY --from=builder /app/apps/worker/dist ./dist
COPY --from=builder /app/apps/worker/package.json ./
COPY --from=builder /app/node_modules ./node_modules

USER worker

CMD ["node", "dist/index.js"]
