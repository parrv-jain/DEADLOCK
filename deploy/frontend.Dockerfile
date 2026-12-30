# From the root of the repository:
#   docker build -f deploy/frontend.Dockerfile -t deadlock-frontend .
ARG NODE=node:24-trixie-slim@sha256:fc3d17e5f2086c620cceb5410af6a7b1e44e6e3079865fbd991101784c896fe6

FROM ${NODE} AS build
WORKDIR /build
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
# Read while building. Neither is a secret: the first one is visible to everybody.
ARG NEXT_PUBLIC_API_URL=same-origin
ARG API_PROXY_URL=http://backend:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} API_PROXY_URL=${API_PROXY_URL}
# `npm run build` also pins the scripts of each page. `next build` alone would leave pages blank.
RUN npm run build && npm prune --omit=dev --no-audit --no-fund && rm -rf .next/cache

FROM ${NODE} AS website
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
WORKDIR /srv/website
COPY --from=build /build/package.json /build/next.config.ts ./
COPY --from=build /build/node_modules node_modules
COPY --from=build /build/lib lib
COPY --from=build /build/.next .next
USER node
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=4 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]
