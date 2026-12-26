"""首次部署时生成本项目 MySQL 的密码，并做成集群里的 Secret（mysql-auth）。

做三件事，密码随机生成，不经过对话，也不进代码仓库：

1. 生成 root 密码与应用账号（sports_event_ms）的密码；
2. 把应用账号的密码写进本地 .env 的 DB_PASSWORD（库、账号、主机、端口一并按线上环境设置）；
3. 经 `ssh personal-server` 把 Secret 应用到服务器的 sports-event-ms 命名空间。

只在首次部署时运行一次：MySQL 只在数据目录为空的第一次启动时按这些值建账号，
之后再运行本脚本改不了库里的密码，所以 Secret 已存在时脚本会直接退出。

用法（项目根目录，解释器用 conda 环境 sports_event_ms）：

    python scripts/create_mysql_secret.py

前提：已执行过 `kubectl apply -f k8s/namespace.yaml`（见 k8s/README.md）。
"""

import re
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
NAMESPACE = "sports-event-ms"
SECRET_NAME = "mysql-auth"
APP_USER = "sports_event_ms"
DB_NAME = "sports_event_ms"
SSH_TARGET = "personal-server"

# 线上库经 SSH 隧道访问，本机端口见 scripts/db_tunnel.sh
ENV_VALUES = {
    "DB_NAME": DB_NAME,
    "DB_USER": APP_USER,
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "3307",
}


def generate_password():
    """32 位 URL 安全的随机串：只有字母、数字、- 和 _，放进 SQL 与 .env 都不需要转义"""
    return secrets.token_urlsafe(24)


def secret_exists():
    result = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            SSH_TARGET,
            f"kubectl -n {NAMESPACE} get secret {SECRET_NAME} -o name",
        ],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and SECRET_NAME in result.stdout


def apply_secret(root_password, app_password):
    manifest = (
        "apiVersion: v1\n"
        "kind: Secret\n"
        "metadata:\n"
        f"  name: {SECRET_NAME}\n"
        f"  namespace: {NAMESPACE}\n"
        "type: Opaque\n"
        "stringData:\n"
        f"  root-password: {root_password}\n"
        f"  app-user: {APP_USER}\n"
        f"  app-password: {app_password}\n"
    )
    # 清单经 SSH 的标准输入传给 kubectl，不在服务器上落盘
    result = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", SSH_TARGET, f"kubectl apply -n {NAMESPACE} -f -"],
        input=manifest,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        sys.exit(f"应用 Secret 失败：\n{result.stderr}")
    print(f"服务器：{result.stdout.strip()}")


def write_env(values):
    """更新 .env：改已有的键，缺的键追加。.env 不入库。"""
    if not ENV_FILE.exists():
        ENV_FILE.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    known = set(re.findall(r"^(\w+)=", "\n".join(lines), flags=re.M))
    updated = []
    seen = set()
    for line in lines:
        key = line.split("=", 1)[0]
        if key in values:
            updated.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            updated.append(line)
    for key, value in values.items():
        if key not in seen and key not in known:
            updated.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(updated) + "\n", encoding="utf-8")


def main():
    if secret_exists():
        sys.exit(
            f"命名空间 {NAMESPACE} 里已有 Secret {SECRET_NAME}，不再生成："
            "改掉它会使 Secret 与库里的密码不一致。需要重置密码时按 k8s/README.md 手动处理。"
        )

    root_password, app_password = generate_password(), generate_password()
    write_env({**ENV_VALUES, "DB_PASSWORD": app_password})
    print(f"本地：已把线上库的连接信息写入 {ENV_FILE.relative_to(ROOT)}（不入库）")
    apply_secret(root_password, app_password)
    print("完成。接着执行 kubectl apply -f k8s/mysql.yaml")


if __name__ == "__main__":
    main()
