# 编译后的前端单独进入 Nginx 镜像，服务启动时不依赖本机 dist。
FROM node:24-bookworm-slim AS builder
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org --replace-registry-host=always
COPY . .
RUN npm run typecheck && npm run build

FROM nginx:alpine
COPY --from=builder /web/dist/ /usr/share/nginx/html/
