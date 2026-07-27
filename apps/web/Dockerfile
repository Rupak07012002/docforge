# syntax=docker/dockerfile:1
#
# This is a pnpm/turborepo monorepo, so the build context must be the repo
# root, not apps/web:
#   docker build -f apps/web/Dockerfile -t docforge-web:latest .
#
# Next.js's standalone output for a workspace app nests server.js under
# its workspace-relative path (apps/web/server.js), with a pruned
# node_modules alongside it - see next.config.ts's `output: "standalone"`.
#
# NEXT_PUBLIC_API_URL is read by client components (lib/api.ts) and gets
# INLINED into the client JS bundle at build time - Next.js does not read
# NEXT_PUBLIC_* vars from the container's runtime environment, so setting
# it via a k8s env var on the running pod has no effect. Pass the target
# environment's API URL as a build-arg instead; that means one image per
# environment (staging vs prod), not one image promoted across both -
# see charts/docforge-web/values.yaml for the corresponding note.
ARG NEXT_PUBLIC_API_URL=https://api.docforge.example.com

FROM node:20-slim AS base
RUN corepack enable

FROM base AS deps
WORKDIR /repo
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml turbo.json ./
COPY apps/web/package.json apps/web/package.json
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile

FROM base AS builder
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
WORKDIR /repo
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /repo/node_modules ./node_modules
COPY --from=deps /repo/apps/web/node_modules ./apps/web/node_modules
COPY . .
RUN pnpm --filter web build

FROM base AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN groupadd --system --gid 1001 nodejs \
    && useradd --system --uid 1001 --gid nodejs nextjs

COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/public ./apps/web/public

USER nextjs
EXPOSE 3000

CMD ["node", "apps/web/server.js"]
