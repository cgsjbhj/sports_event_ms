# syntax=docker/dockerfile:1
# 前端镜像：Node 构建单页应用，Nginx 托管构建产物并把 /api 转发给后端（产品方案 3.5 节）。
# 构建上下文是仓库根目录：docker build -f docker/web.Dockerfile .

# ---- 第一阶段：构建 ----
FROM node:22-alpine AS build

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
RUN npm run build

# ---- 第二阶段：运行 ----
FROM nginx:stable-alpine

COPY docker/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dist /usr/share/nginx/html

# 配置文件在构建时就校验一次
RUN nginx -t

# 以镜像自带的 nginx 用户（UID 101）运行，不经过镜像的入口脚本。写成数字的 UID：集群按数字确认它不是 root
USER 101
EXPOSE 8080

ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]
