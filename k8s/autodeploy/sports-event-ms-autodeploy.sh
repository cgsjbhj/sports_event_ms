#!/usr/bin/env bash
# 拉取式自动发布：轮询 GHCR 上两个镜像 :main 标签的 digest，变了就更新 k8s 里的 Deployment。
# 与服务器上 one-night-autodeploy.sh 是同一种做法，区别是这里要同时更新两个容器，
# 并在应用发布成功后更新定时任务用的镜像。
#
# 安装方法见 k8s/README.md；日志：sudo journalctl -u sports-event-ms-autodeploy -f
set -euo pipefail

REG=ghcr.io
OWNER=cgsjbhj
NS=sports-event-ms
DEPLOY=app
CRONJOB=update-event-status
# 记下发布失败的那一对 digest：同一对不再重试，等新的镜像推上来
STATE_DIR=/var/lib/sports-event-ms-autodeploy
FAILED="$STATE_DIR/failed-digest"
ACCEPT="application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json"

log() { echo "$(date '+%F %T') $*"; }

if ! kubectl -n "$NS" get deploy "$DEPLOY" -o name >/dev/null 2>&1 \
  || ! kubectl -n "$NS" get cronjob "$CRONJOB" -o name >/dev/null 2>&1; then
  log "应用还没有部署（缺少 Deployment 或 CronJob），跳过"
  exit 0
fi

# GHCR 的拉取凭证复用 k3s 的镜像仓库配置
PASS=$(awk '/ghcr.io/{f=1} f&&/password:/{print $2; exit}' /etc/rancher/k3s/registries.yaml)

# 取某个镜像 :main 标签当前的 digest；$1 是镜像名
digest_of() {
  local token
  token=$(curl -sf -u "$OWNER:$PASS" "https://ghcr.io/token?scope=repository:$OWNER/$1:pull" \
    | python3 -c 'import sys, json; print(json.load(sys.stdin)["token"])')
  curl -sf -H "Authorization: Bearer $token" -H "Accept: $ACCEPT" -o /dev/null -D - \
    "https://ghcr.io/v2/$OWNER/$1/manifests/main" \
    | tr -d '\r' | awk 'tolower($1)=="docker-content-digest:"{print $2}'
}

# Deployment 里某个容器正在使用的镜像；$1 是容器名
current_image() {
  kubectl -n "$NS" get deploy "$DEPLOY" \
    -o jsonpath="{.spec.template.spec.containers[?(@.name==\"$1\")].image}"
}

API_DIGEST=$(digest_of sports-event-ms-api)
WEB_DIGEST=$(digest_of sports-event-ms-web)
if [ -z "$API_DIGEST" ] || [ -z "$WEB_DIGEST" ]; then
  log "ERROR: 取不到镜像的 digest"
  exit 1
fi
API_IMAGE="$REG/$OWNER/sports-event-ms-api@$API_DIGEST"
WEB_IMAGE="$REG/$OWNER/sports-event-ms-web@$WEB_DIGEST"

CURRENT_API=$(current_image api)
CURRENT_WEB=$(current_image web)
CURRENT_CRON=$(kubectl -n "$NS" get cronjob "$CRONJOB" -o jsonpath='{.spec.jobTemplate.spec.template.spec.containers[0].image}')

if [ "$CURRENT_API" = "$API_IMAGE" ] && [ "$CURRENT_WEB" = "$WEB_IMAGE" ] \
  && [ "$CURRENT_CRON" = "$API_IMAGE" ]; then
  exit 0
fi

if [ -f "$FAILED" ] && [ "$(cat "$FAILED")" = "$API_DIGEST $WEB_DIGEST" ]; then
  log "这一版镜像上次发布失败，等新的镜像推上来再试（要重试就删掉 $FAILED）"
  exit 0
fi

if [ "$CURRENT_API" != "$API_IMAGE" ] || [ "$CURRENT_WEB" != "$WEB_IMAGE" ]; then
  log "update api: $CURRENT_API -> $API_IMAGE"
  log "update web: $CURRENT_WEB -> $WEB_IMAGE"
  kubectl -n "$NS" set image "deployment/$DEPLOY" "api=$API_IMAGE" "web=$WEB_IMAGE"
  if kubectl -n "$NS" rollout status "deployment/$DEPLOY" --timeout=240s; then
    rm -f "$FAILED"
    log "deployed"
  else
    # 新版本没有在限定时间内就绪（镜像拉不下来、探针不过等）：回到上一版，旧 Pod 一直在服务。
    # 首次部署没有上一版可回，这时只能等人工处理
    log "ERROR: 新版本没有就绪，回滚到上一版"
    kubectl -n "$NS" rollout undo "deployment/$DEPLOY" || log "ERROR: 回滚失败（首次部署没有上一版），需要人工处理"
    mkdir -p "$STATE_DIR" && echo "$API_DIGEST $WEB_DIGEST" > "$FAILED"
    exit 1
  fi
fi

# 应用发布成功后，再让定时任务用上同一个镜像
if [ "$CURRENT_CRON" != "$API_IMAGE" ]; then
  kubectl -n "$NS" set image "cronjob/$CRONJOB" "update-event-status=$API_IMAGE"
  log "cronjob updated"
fi
