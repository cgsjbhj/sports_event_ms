#!/usr/bin/env bash
# 本机开发时连接线上数据库的隧道。线上 MySQL 只在集群内可达，不对公网开放 3306，
# 所以本机经 SSH 连到服务器，再用 kubectl port-forward 转到集群里的 Service。
#
# 用法：在项目根目录执行，保持这个终端开着，用完按 Ctrl+C 断开。
#   bash scripts/db_tunnel.sh
# 本机监听 127.0.0.1:3307，与 .env 里的 DB_HOST / DB_PORT 对应。
# 前提：本机 ~/.ssh/config 里有 personal-server 别名（见工作区 CLAUDE.md「个人服务器」）。

set -euo pipefail

LOCAL_PORT="${DB_TUNNEL_LOCAL_PORT:-3307}"
# 服务器一侧的监听端口。上一次的隧道没有正常断开时，残留的 kubectl 会继续占着默认端口
# （报错「Unable to listen on port 3306」）。这时可以换一个端口，或登录服务器结束残留的进程：
#   DB_TUNNEL_REMOTE_PORT=13306 bash scripts/db_tunnel.sh
REMOTE_PORT="${DB_TUNNEL_REMOTE_PORT:-3306}"
NAMESPACE=sports-event-ms

echo "数据库隧道：本机 127.0.0.1:${LOCAL_PORT} -> ${NAMESPACE}/svc/mysql:${REMOTE_PORT}（Ctrl+C 断开）"
exec ssh -o ExitOnForwardFailure=yes \
  -L "${LOCAL_PORT}:127.0.0.1:${REMOTE_PORT}" personal-server \
  kubectl -n "${NAMESPACE}" port-forward "svc/mysql" "${REMOTE_PORT}:3306" --address 127.0.0.1
