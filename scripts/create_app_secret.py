"""首次部署应用时准备线上库与 Secret（sports-app-env）。

做三件事，密码与密钥随机生成，不经过对话，也不进代码仓库：
1. 在集群里的 MySQL 上建一个线上库和只授权这个库的账号，与开发用的库分开；
2. 生成 Django 的密钥；
3. 把库的连接信息、允许访问的主机名（域名与服务器的公网地址）和密钥
   做成命名空间 sports-event-ms 里的 Secret sports-app-env。

只能运行一次：Secret 已存在时脚本直接退出；库与账号建好之后重复运行会在建库这一步报错。
用法（项目根目录，解释器用 conda 环境 sports_event_ms）：

    python scripts/create_app_secret.py --host sports.zwsly.ltd

域名要与 k8s/app.yaml 里 Ingress 的一致。前提：命名空间与 MySQL 已部署（见 k8s/README.md）。
"""

import argparse
import secrets
import subprocess
import sys

NAMESPACE = "sports-event-ms"
SECRET_NAME = "sports-app-env"
# 线上库与开发库 sports_event_ms 分开，账号同样只授权这一个库
DB_NAME = "sports_event_ms_prod"
DB_USER = "sports_event_ms_prod"
SSH_TARGET = "personal-server"


def generate_password():
    """32 位 URL 安全的随机串：只有字母、数字、- 和 _，放进 SQL 不需要转义"""
    return secrets.token_urlsafe(24)


def ssh(remote_command, stdin=None):
    """在服务器上执行一条命令；stdin 经 SSH 的标准输入传过去，不在服务器上落盘"""
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", SSH_TARGET, remote_command],
        input=stdin,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )


def secret_exists():
    result = ssh(f"kubectl -n {NAMESPACE} get secret {SECRET_NAME} -o name")
    return result.returncode == 0 and SECRET_NAME in result.stdout


def create_database(password):
    """在集群里的 MySQL 上建库与账号。密码只经标准输入传给 mysql，不出现在命令行里"""
    sql = (
        f"CREATE DATABASE `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
        f"CREATE USER '{DB_USER}'@'%' IDENTIFIED BY '{password}';\n"
        f"GRANT ALL PRIVILEGES ON `{DB_NAME}`.* TO '{DB_USER}'@'%';\n"
    )
    # root 密码取自 Pod 的环境变量，由 Pod 里的 shell 展开（\$ 是为了不让服务器上的 shell 先展开）
    remote = (
        f"kubectl -n {NAMESPACE} exec -i deploy/mysql -- "
        'sh -c "MYSQL_PWD=\\$MYSQL_ROOT_PASSWORD exec mysql -uroot"'
    )
    result = ssh(remote, sql)
    output = (result.stdout + result.stderr).replace(password, "***")
    if result.returncode != 0 or "ERROR" in output:
        sys.exit(f"建库或建账号失败：\n{output}")
    print(f"服务器：MySQL 上已建库 {DB_NAME} 与账号 {DB_USER}（只授权这个库）")


def apply_secret(values):
    manifest = (
        "apiVersion: v1\n"
        "kind: Secret\n"
        "metadata:\n"
        f"  name: {SECRET_NAME}\n"
        f"  namespace: {NAMESPACE}\n"
        "type: Opaque\n"
        "stringData:\n" + "".join(f"  {key}: {value}\n" for key, value in values.items())
    )
    # 清单经 SSH 的标准输入传给 kubectl，不在服务器上落盘
    result = ssh(f"kubectl apply -n {NAMESPACE} -f -", manifest)
    if result.returncode != 0:
        sys.exit(f"应用 Secret 失败：\n{result.stderr}")
    print(f"服务器：{result.stdout.strip()}")


def public_ip():
    """服务器的公网地址：直接用 IP 访问时，请求头里的主机名就是它。从云主机的元数据接口取，不打印"""
    result = ssh(
        "curl -sf -m 5 http://metadata.tencentyun.com/latest/meta-data/public-ipv4",
    )
    address = result.stdout.strip()
    if result.returncode != 0 or address.count(".") != 3 or not address.replace(".", "").isdigit():
        sys.exit("取不到服务器的公网地址，请用 --ip 指定")
    return address


def main():
    parser = argparse.ArgumentParser(description="准备线上库与应用的 Secret（只能运行一次）")
    parser.add_argument("--host", required=True, help="域名，须与 k8s/app.yaml 里 Ingress 的一致")
    parser.add_argument("--ip", help="服务器的公网地址；不填时从云主机的元数据接口自动获取")
    args = parser.parse_args()
    if secret_exists():
        sys.exit(
            f"命名空间 {NAMESPACE} 里已有 Secret {SECRET_NAME}，不再生成。"
            "要改主机名或密钥时手动重建这个 Secret，再滚动重启应用（见 k8s/README.md）。"
        )

    # 域名与公网地址都能访问：备案之前先用地址，之后用域名
    allowed_hosts = f"{args.host},{args.ip or public_ip()}"

    db_password = generate_password()
    create_database(db_password)
    apply_secret(
        {
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(48),
            "DJANGO_ALLOWED_HOSTS": allowed_hosts,
            "DB_NAME": DB_NAME,
            "DB_USER": DB_USER,
            "DB_PASSWORD": db_password,
        }
    )
    print("完成。接着执行 kubectl apply -f k8s/app.yaml，并建初始的管理员账号（见 k8s/README.md）")


if __name__ == "__main__":
    main()
