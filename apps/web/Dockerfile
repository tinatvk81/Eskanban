# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-bookworm-slim AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=dependencies /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000

RUN groupadd --system --gid 10001 eskanban \
    && useradd --system --uid 10001 --gid eskanban --home-dir /app eskanban

COPY --from=builder --chown=eskanban:eskanban /app/.next/standalone ./
COPY --from=builder --chown=eskanban:eskanban /app/.next/static ./.next/static
COPY --from=builder --chown=eskanban:eskanban /app/public ./public

USER eskanban
EXPOSE 3000
CMD ["node", "server.js"]
