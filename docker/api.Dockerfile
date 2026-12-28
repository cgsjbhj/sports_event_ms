# 后端镜像：Python 3.12 + Gunicorn，提供 /api/v1 接口（产品方案 3.1、3.5 节）。
# 构建上下文是仓库根目录：docker build -f docker/api.Dockerfile .

# ---- 第一阶段：编译依赖 ----
# mysqlclient 在 Linux 上只有源码包，要现编译，所以这里需要编译工具与 MySQL 客户端库的头文件
FROM python:3.12-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /wheels
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# ---- 第二阶段：运行 ----
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1

# mysqlclient 运行时链接的客户端库
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-mysql-client \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels /wheels/*.whl \
    && rm -rf /wheels

COPY requirements.txt manage.py ./
COPY sports_event_ms/ sports_event_ms/
COPY apps/ apps/
COPY docker/api-entrypoint.sh /usr/local/bin/api-entrypoint.sh

# 以非 root 身份运行（app，UID 1000）。写成数字的 UID：集群按数字确认它不是 root
RUN useradd --create-home --shell /usr/sbin/nologin --uid 1000 app \
    && chmod 755 /usr/local/bin/api-entrypoint.sh

# 构建时自检：Django 的系统检查通过，Gunicorn 能加载应用。
# 连库的配置只是占位，只在这一步生效，也不会去连数据库；真正的配置在运行时由环境变量给出
RUN DJANGO_DEBUG=true DB_NAME=check DB_USER=check DB_PASSWORD=check DB_HOST=127.0.0.1 \
        python manage.py check \
    && DJANGO_DEBUG=true DB_NAME=check DB_USER=check DB_PASSWORD=check DB_HOST=127.0.0.1 \
        gunicorn --check-config sports_event_ms.wsgi:application

USER 1000

EXPOSE 8000

ENTRYPOINT ["api-entrypoint.sh"]
