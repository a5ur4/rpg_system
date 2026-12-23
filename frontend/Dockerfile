# Contexto: frontend/. Estágios: `prod` (uso real) e `dev` (recarga automática).

FROM node:22.22.1-trixie-slim AS base
ENV COREPACK_HOME=/opt/corepack \
    COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    NEXT_TELEMETRY_DISABLED=1
WORKDIR /app/frontend

FROM base AS deps
RUN corepack enable && corepack prepare pnpm@12.15.0 --activate && chmod -R a+rX /opt/corepack
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN --mount=type=cache,id=cripta-pnpm,target=/pnpm/store \
    pnpm install --frozen-lockfile --store-dir /pnpm/store

FROM deps AS dev
COPY . .
# O `next dev` grava em .next, next-env.d.ts e tsconfig.json.
RUN mkdir -p .next && chown node:node . .next tsconfig.json
USER node
HEALTHCHECK --interval=10s --timeout=10s --start-period=60s --start-interval=2s \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node_modules/.bin/next", "dev", "--hostname", "0.0.0.0", "--port", "3000"]

FROM deps AS build
COPY . .
# Entra no JavaScript do navegador, por isso é definida na construção.
ARG NEXT_PUBLIC_API_PORT=8000
ENV NEXT_PUBLIC_API_PORT=$NEXT_PUBLIC_API_PORT \
    NEXT_OUTPUT=standalone
RUN mkdir -p public && node_modules/.bin/next build

FROM base AS prod
ENV NODE_ENV=production \
    HOSTNAME=0.0.0.0 \
    PORT=3000
COPY --from=build /app/frontend/.next/standalone ./
COPY --from=build /app/frontend/.next/static ./.next/static
COPY --from=build /app/frontend/public ./public
USER node
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "server.js"]
