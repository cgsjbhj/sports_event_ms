# k8s/：线上数据库

本项目的 MySQL 部署在个人服务器（腾讯云 CVM，k3s 单节点）上，不在本机建库。本目录是它的部署清单和说明；应用本身的部署清单（Nginx + Gunicorn）留到后续阶段再加。

## 资源

都在命名空间 `sports-event-ms` 里，与同一集群上其他项目的命名空间相互隔离。

| 清单 | 资源 | 说明 |
|---|---|---|
| `namespace.yaml` | Namespace `sports-event-ms` | 本项目的命名空间 |
| `mysql.yaml` | ConfigMap `mysql-config` | 面向小内存节点的 MySQL 配置 |
| | PVC `mysql-data` | 10Gi 数据盘，`local-path` 存储类 |
| | Deployment `mysql` | MySQL 8.0.46，单副本；内存上限 512Mi（实测约 128Mi），CPU 上限 1 核 |
| | Service `mysql` | ClusterIP 3306，**只在集群内可达**，不对公网开放 |
| （脚本生成） | Secret `mysql-auth` | root 密码与应用账号密码，不入库 |

节点只有 3.6 GB 内存，上面还跑着别的服务，所以 MySQL 关掉了 `performance_schema` 并调小了缓冲池。

## 首次部署

在项目根目录执行。1、3 两步改动集群，4 在库里执行了授权，属于服务器的变更操作。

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

   镜像在第一次启动时建出库 `sports_event_ms` 和账号 `sports_event_ms`，账号只授权本库。

4. 给测试库授权。Django 跑自动化测试时会单独建 `test_sports_event_ms`，需要这一条：

   ```bash
   ssh personal-server 'kubectl -n sports-event-ms exec -i deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysql -uroot"' <<'SQL'
   GRANT ALL PRIVILEGES ON `test_sports_event_ms`.* TO 'sports_event_ms'@'%';
   SQL
   ```

5. 建表：先起隧道（见下），再执行 `python manage.py migrate` 和 `python manage.py create_admin`（创建初始管理员）。

## 本机怎么连

MySQL 不对公网开放，本机开发时经 SSH 隧道访问：

```bash
bash scripts/db_tunnel.sh
```

它在本机监听 `127.0.0.1:3307`，与 `.env` 里的 `DB_HOST` / `DB_PORT` 对应；这个终端保持开着，用完按 Ctrl+C。前提是本机 `~/.ssh/config` 里有 `personal-server` 别名。

因为隔着网络，测试比连本机库慢一些：239 个测试约 43 秒。

## 运维

以下都会读取或改动服务器状态，执行前先征得同意。

```bash
# 状态
ssh personal-server 'kubectl -n sports-event-ms get pods,pvc,svc -o wide'
ssh personal-server 'kubectl top pod -n sports-event-ms'
ssh personal-server 'kubectl -n sports-event-ms logs deploy/mysql --tail=100'

# 进库查看（密码经环境变量传入，不出现在命令行里）
ssh personal-server 'kubectl -n sports-event-ms exec -it deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysql -uroot"'

# 备份到本机
ssh personal-server 'kubectl -n sports-event-ms exec deploy/mysql -- sh -c "MYSQL_PWD=\$MYSQL_ROOT_PASSWORD exec mysqldump -uroot --single-transaction sports_event_ms"' > sports_event_ms_backup.sql
```

- **数据盘**：`local-path` 存储类把数据放在节点磁盘上，回收策略是 Delete。删除 PVC 或命名空间会连同数据一起删掉，删除前先备份。
- **重置密码**：进库执行 `ALTER USER 'sports_event_ms'@'%' IDENTIFIED BY '新密码'`，再同步改本地 `.env` 和集群里的 Secret（`kubectl -n sports-event-ms create secret generic mysql-auth --from-literal=... --dry-run=client -o yaml | kubectl apply -f -`）。Secret 里的值只在 MySQL 第一次启动时生效，之后改它不会改库里的密码。
- **忘记管理员密码**：数据库密码还在的前提下，用另一个管理员账号在后台改；一个管理员都没有时，用 `create_admin` 命令再建一个。
