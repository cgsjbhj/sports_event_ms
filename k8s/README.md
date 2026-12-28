# k8s/：部署清单与说明

本项目部署在个人服务器（腾讯云 CVM，k3s 单节点）上：数据库与应用都在集群里，应用由 CI 构建成镜像后自动发布。本目录是全部清单与说明。数据库不在本机建。

访问入口有两个：

- `http://<服务器IP>/`：域名备案之前先用它访问，明文 HTTP；
- `https://sports.zwsly.ltd`：证书由 cert-manager 自动签发，域名备案并加上子域名解析后可用。

## 资源

都在命名空间 `sports-event-ms` 里，与同一集群上其他项目的命名空间相互隔离。

| 清单 | 资源 | 说明 |
|---|---|---|
| `namespace.yaml` | Namespace `sports-event-ms` | 本项目的命名空间 |
| `mysql.yaml` | ConfigMap `mysql-config` | 面向小内存节点的 MySQL 配置 |
| | PVC `mysql-data` | 10Gi 数据盘，`local-path` 存储类 |
| | Deployment `mysql` | MySQL 8.0.46，单副本；内存上限 512Mi（实测约 128Mi），CPU 上限 1 核 |
| | Service `mysql` | ClusterIP 3306，**只在集群内可达**，不对公网开放 |
| `app.yaml` | Deployment `app` | 一个 Pod 两个容器：`web`（Nginx，托管前端构建产物并把 `/api` 转给同一 Pod 里的 `api`）与 `api`（Gunicorn 提供 Django 接口，启动时先执行数据库迁移）。各一个副本 |
| | Service `app` | ClusterIP 80，集群内的入口 |
| | Ingress `app` | 上面两个访问入口；TLS 证书由 cert-manager 用 `letsencrypt-prod` 签发 |
| | CronJob `update-event-status` | 每小时执行一次 `manage.py update_event_status`，赛事状态按日期自动变更（规则 R-12） |
| （脚本生成） | Secret `mysql-auth` | 开发库的 root 密码与应用账号密码，不入库 |
| （脚本生成） | Secret `sports-app-env` | 应用的 Django 密钥、允许访问的主机名、线上库的连接信息，不入库 |
| （手工创建） | Secret `sports-admin` | 线上初始管理员的账号与密码，不入库 |
| `autodeploy/` | 脚本与两个 systemd 单元 | 服务器上的自动发布（拉取式），见下文 |

节点只有 3.6 GB 内存，上面还跑着别的服务，所以 MySQL 关掉了 `performance_schema` 并调小了缓冲池；应用两个容器的内存上限合计 576Mi。

镜像在 GHCR（`ghcr.io/cgsjbhj/sports-event-ms-api`、`sports-event-ms-web`），构建文件在仓库根的 `docker/`。清单里写的是占位标签 `:main`，自动发布每次用 digest 精确覆盖。

## 首次部署

在项目根目录执行。这些步骤都会改动集群或服务器，执行前先确认。前提是 `~/.ssh/config` 里有 `personal-server` 别名。

### 1. MySQL

1. 建命名空间：

   ```bash
   ssh personal-server 'kubectl apply -f -' < k8s/namespace.yaml
   ```

2. 生成密码并建 Secret：`python scripts/create_mysql_secret.py`。它随机生成 root 与应用账号的密码，把应用账号的连接信息写进本地 `.env`，再把 Secret 经 SSH 应用到服务器。密码不经过对话，也不进仓库。**只能运行一次**：MySQL 只在数据目录为空的第一次启动时按这些值建账号，之后再运行改不了库里的密码，所以 Secret 已存在时脚本会直接退出。

3. 部署 MySQL：

   ```bash
   ssh personal-server 'kubectl apply -f -' < k8s/mysql.yaml
   ssh personal-server 'kubectl -n sports-event-ms rollout status deploy/mysql'
   ```

   镜像在第一次启动时建出库 `sports_event_ms` 和账号 `sports_event_ms`，账号只授权本库。这是**开发用的库**。

4. 给测试库授权。Django 跑自动化测试时会单独建 `test_sports_event_ms`，需要这一条：

   ```bash
   ssh personal-server 'kubectl -n sports-event-ms exec -i deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysql -uroot"' <<'SQL'
   GRANT ALL PRIVILEGES ON `test_sports_event_ms`.* TO 'sports_event_ms'@'%';
   SQL
   ```

5. 开发库建表：先起隧道（见下），再执行 `python manage.py migrate` 和 `python manage.py create_admin`（创建开发用的管理员）。

### 2. 线上库与应用的 Secret

```bash
python scripts/create_app_secret.py --host sports.zwsly.ltd
```

它随机生成密码，在 MySQL 上建**线上用的库** `sports_event_ms_prod` 和只授权这个库的账号（与开发库分开），再生成 Django 的密钥，连同允许访问的主机名（域名与服务器的公网地址，后者从云主机的元数据接口自动获取）做成 Secret `sports-app-env`。密码同样不经过对话、不进仓库，**只能运行一次**。

### 3. 镜像

把代码推到 `main` 后，CI 会自动构建并推送两个镜像（见 `.github/workflows/ci.yml`）。首次部署要等第一次构建完成，再进行下一步，否则 Pod 拉不到镜像。拉取私有镜像用的是 k3s 的镜像仓库配置里已有的 GHCR 凭证，不需要额外配置。

### 4. 应用

```bash
ssh personal-server 'kubectl apply -f -' < k8s/app.yaml
ssh personal-server 'kubectl -n sports-event-ms rollout status deploy/app'
```

`api` 宻器启动时会先把线上库的表结构迁移到最新。

### 5. 初始管理员

线上库是空的，要建第一个管理员。密码在服务器上随机生成，存进 Secret `sports-admin`，不经过对话：

```bash
ssh personal-server 'bash -s' <<'SH'
set -e
kubectl -n sports-event-ms create secret generic sports-admin \
  --from-literal=username=admin --from-literal=password="$(openssl rand -base64 24)"
kubectl -n sports-event-ms get secret sports-admin -o jsonpath='{.data.password}' | base64 -d \
  | kubectl -n sports-event-ms exec -i deploy/app -c api -- sh -c 'read -r ADMIN_PASSWORD; export ADMIN_PASSWORD; python manage.py create_admin --username admin'
SH
```

之后的管理员与裁判账号在控制台的「用户管理」里新增。忘记密码时取回：

```bash
ssh personal-server 'kubectl -n sports-event-ms get secret sports-admin -o jsonpath="{.data.password}" | base64 -d'
```

### 6. 访问

- **用 IP 访问**：腾讯云安全组要放行 TCP:80，并限定为需要访问的来源。打开 `http://<服务器IP>/`。
- **用域名访问**：在域名的解析里加一条 A 记录，`sports` 指向服务器的公网地址。证书由 cert-manager 自动申请；域名完成备案后，打开 `https://sports.zwsly.ltd`。

### 7. 自动发布

把 `autodeploy/` 里的脚本和两个单元装到服务器上并启动定时器：

```bash
ssh personal-server 'sudo install -m 755 /dev/stdin /usr/local/bin/sports-event-ms-autodeploy.sh' < k8s/autodeploy/sports-event-ms-autodeploy.sh
ssh personal-server 'sudo tee /etc/systemd/system/sports-event-ms-autodeploy.service >/dev/null' < k8s/autodeploy/sports-event-ms-autodeploy.service
ssh personal-server 'sudo tee /etc/systemd/system/sports-event-ms-autodeploy.timer >/dev/null' < k8s/autodeploy/sports-event-ms-autodeploy.timer
ssh personal-server 'sudo systemctl daemon-reload && sudo systemctl enable --now sports-event-ms-autodeploy.timer'
```

脚本要读 k3s 的镜像仓库配置（`/etc/rancher/k3s/registries.yaml`）里的 GHCR 凭证，所以以 root 身份由 systemd 运行，不需要在 GitHub 侧保存任何凭证。

## 发布流程

```
git push origin main
  → GitHub Actions：后端测试与静态检查、前端 lint 与构建（合并请求也跑这两步）
  → 全部通过后构建两个镜像，推送 ghcr.io/cgsjbhj/sports-event-ms-{api,web}:main 与 :sha-<短提交号>
  → 服务器上的 systemd 定时器每 2 分钟轮询一次两个镜像 :main 的 digest
  → digest 变了 → kubectl set image（按 digest 固定本次构建）→ 滚动更新 → 再更新定时任务用的镜像
```

- 新 Pod 就绪后旧 Pod 才下线，发布过程中服务不中断。
- 新版本 4 分钟内没有就绪（镜像拉不下来、探针不过等）时，脚本回滚到上一版，并记住这一对 digest，等新的镜像推上来再试。
- 只改了文档（`**.md`、`doc/**`）的推送不触发构建。
- 清单本身（`k8s/app.yaml`）的改动不会自动应用，需要手工执行一次 `kubectl apply`；资源限额、探针、环境变量都在清单里。

## 本机怎么连开发库

MySQL 不对公网开放，本机开发时经 SSH 隧道访问开发库：

```bash
bash scripts/db_tunnel.sh
```

它在本机监听 `127.0.0.1:3307`，与 `.env` 里的 `DB_HOST` / `DB_PORT` 对应；这个终端保持开着，用完按 Ctrl+C。前提是本机 `~/.ssh/config` 里有 `personal-server` 别名。

因为隔着网络，测试比连本机库慢一些：全量 800 多个测试约 5 分钟。

线上库与开发库是两个库。要在线上库里查看数据，用下文「运维」里「进库查看」的命令进 MySQL，再 `USE sports_event_ms_prod`。

## 运维

以下都会读取或改动服务器状态，执行前先征得同意。

```bash
# 应用
ssh personal-server 'kubectl -n sports-event-ms get pods,pvc,svc,ingress,cronjob'
ssh personal-server 'kubectl -n sports-event-ms get pods,pvc,svc -o wide'
ssh personal-server 'kubectl -n sports-event-ms logs deploy/app -c api --tail=200'
ssh personal-server 'kubectl -n sports-event-ms logs deploy/app -c web --tail=200'
ssh personal-server 'kubectl -n sports-event-ms rollout status deploy/app'
ssh personal-server 'kubectl -n sports-event-ms rollout undo deploy/app'     # 回滚上一版
ssh personal-server 'kubectl top nodes && kubectl top pods -A'

# 定时任务（赛事状态自动变更）最近几次的执行情况
ssh personal-server 'kubectl -n sports-event-ms get jobs'
ssh personal-server 'kubectl -n sports-event-ms logs job/update-event-status-<编号>'

# MySQL
ssh personal-server 'kubectl -n sports-event-ms logs deploy/mysql --tail=100'

# 进库查看（密码经环境变量传入，不出现在命令行里）
ssh personal-server 'kubectl -n sports-event-ms exec -it deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysql -uroot"'

# 备份到本机
ssh personal-server 'kubectl -n sports-event-ms exec deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysqldump -uroot --single-transaction sports_event_ms"' > sports_event_ms_backup.sql

# 自动发布
ssh personal-server 'sudo journalctl -u sports-event-ms-autodeploy -f'           # 发布日志
ssh personal-server 'sudo systemctl disable --now sports-event-ms-autodeploy.timer'   # 暂停自动发布
ssh personal-server 'sudo systemctl enable --now sports-event-ms-autodeploy.timer'    # 恢复
```

- **数据盘**：`local-path` 存储类把数据放在节点磁盘上，回收策略是 Delete。删除 PVC 或命名空间会连同数据一起删掉，删除前先备份。
- **重置密码**：进库执行 `ALTER USER 'sports_event_ms'@'%' IDENTIFIED BY '新密码'`，再同步改本地 `.env` 和集群里的 Secret（`kubectl -n sports-event-ms create secret generic mysql-auth --from-literal=... --dry-run=client -o yaml | kubectl apply -f -`）。Secret 里的值只在 MySQL 第一次启动时生效，之后改它不会改库里的密码。
- **改应用的配置**：主机名或密钥在 Secret `sports-app-env` 里，改完执行 `kubectl -n sports-event-ms rollout restart deploy/app` 才生效；定时任务用的也是这个 Secret，下次运行时生效。
- **忘记管理员密码**：数据库密码还在的前提下，用另一个管理员账号在后台改；一个管理员都没有时，按上文「初始管理员」的命令再建一个（先删掉旧的 Secret `sports-admin`）。

## 安全说明

- **用 IP 访问是明文 HTTP**：这是域名备案之前的过渡方式，账号密码在网络上不加密。安全组要限定来源；备案完成后改用 `https://sports.zwsly.ltd`。
- 认证用 Token（JWT），放在请求头里，不用 Cookie；接口只接收 JSON、只返回 JSON，所以没有启用 Django 的 CSRF 中间件。
- 没有 HSTS 与 HTTP 到 HTTPS 的强制跳转：域名入口请用 `https://` 前缀访问。
- 两个容器都以非 root 身份运行，根文件系统只读，去掉了全部 capabilities。
- `check --deploy` 里的 `SECURE_SSL_REDIRECT`、`SECURE_HSTS_SECONDS`、CSRF 三条提示属于上面说明的情况，没有处理。
