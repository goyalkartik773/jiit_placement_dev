# syntax=docker/dockerfile:1
# =============================================================================
# JIIT Placement — SPA image.
#
# Stage 1 runs `npm run build` (tsc --noEmit && vite build), stage 2 serves the
# static bundle with nginx. Nothing in here ever knows the backend's address:
# VITE_API_BASE_URL is injected as a build ARG and is EMPTY for production, so
# the browser calls same-origin /api/... and nginx only serves files.
# =============================================================================

# ---------------------------------------------------------------- stage 1 ----
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Empty by default = same-origin. Set only for a non-production build.
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

# `npm run build` type-checks first, so a type error fails the image build.
RUN npm run build

# ---------------------------------------------------------------- stage 2 ----
FROM nginx:1.27-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
