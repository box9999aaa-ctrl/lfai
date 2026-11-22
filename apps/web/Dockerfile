FROM node:24-alpine AS base
RUN corepack enable

FROM base AS deps
WORKDIR /app
# Slow or unstable connections: wait longer and retry before giving up.
ENV npm_config_fetch_retries=8 \
    npm_config_fetch_timeout=180000
COPY package.json pnpm-workspace.yaml ./
COPY packages/case-schema/package.json packages/case-schema/
COPY packages/design-tokens/package.json packages/design-tokens/
COPY packages/i18n/package.json packages/i18n/
COPY apps/web/package.json apps/web/
RUN pnpm install --filter @lfai/web...

FROM base AS builder
WORKDIR /app
COPY package.json pnpm-workspace.yaml ./
ENV NEXT_STANDALONE=1
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
COPY --from=deps /app/node_modules ./node_modules
COPY --from=deps /app/apps/web/node_modules ./apps/web/node_modules
COPY --from=deps /app/packages ./packages
COPY packages ./packages
COPY apps/web ./apps/web
RUN pnpm --filter @lfai/web build

FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
# Docker sets HOSTNAME to the container id, and the Next server would listen only on that
# address; the healthcheck and port mapping need it on every interface.
ENV HOSTNAME=0.0.0.0 \
    PORT=3000
COPY --from=builder /app/apps/web/.next/standalone ./
COPY --from=builder /app/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder /app/apps/web/public ./apps/web/public
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
