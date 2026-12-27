# sports_event_ms

体育赛事管理系统（毕业设计）。后端在仓根（Django），前端在 `frontend/`，文档与文档生成器在 `doc/`。第 1 阶段「基础框架与用户权限」与第 2 阶段「赛事与报名」的前后端代码已完成（2026-12-27）。

## 定位与技术栈

面向校园及群众性体育赛事的管理系统，B/S 架构、前后端分离。功能范围以 `doc/产品方案-体育赛事管理系统的设计与实现.docx` 第 2 章的功能点清单为准，共六个模块：用户权限、赛事管理、运动员报名、赛程管理、成绩管理、公告。

- 后端：Python 3.12、Django 5.2 LTS、Django REST framework，认证用 djangorestframework-simplejwt（Token）
- 前端：Vue 3（JavaScript，不上 TypeScript）、Vite、Vue Router、Pinia、Axios
- 数据库：MySQL 8.0（InnoDB，utf8mb4），与依据材料一致，不使用 SQLite。**库部署在个人的线上服务器上**（k3s 命名空间 `sports-event-ms`），本机不建库；账号只授权本库与测试库，见 `k8s/README.md`
- 权限模型：RBAC（用户 → 角色 → 权限）。三个内置角色，每个用户只属一个角色；角色的权限可在后台配置，管理员角色固定拥有全部权限

## 基线分支

`main`；功能分支 `feature/<主题>`，修复分支 `fix/<主题>`。

## 构建·测试·lint 命令

后端命令在项目根执行，解释器用 conda 环境 `sports_event_ms`，并带上 `PYTHONUTF8=1`（否则中文输出乱码）。连库的命令（runserver、migrate、test）执行前要先起隧道：`bash scripts/db_tunnel.sh`，另开一个终端保持运行。隧道报 `Unable to listen on port 3306` 时，是服务器上残留着上一次的转发进程：换一个远程端口 `DB_TUNNEL_REMOTE_PORT=13306 bash scripts/db_tunnel.sh`，或登录服务器结束残留进程（结束服务器上的进程须先征得用户同意）。

- 运行：`python manage.py runserver 127.0.0.1:8000`
- 测试：`python manage.py test apps`。Django 在线上 MySQL 上单独建测试库 `test_sports_event_ms`，跑完即删，不碰正式库。全量约 3 分钟，其中并发用例（`TransactionTestCase`）占一半以上
- lint：`python -m ruff check .`；格式检查：`python -m ruff format --check .`（范围见 `ruff.toml`，不含 `doc/gen`）
- 系统检查：`python manage.py check`
- 赛事状态定时任务：`python manage.py update_event_status`，可反复执行。部署后由 cron 或 k8s CronJob 每小时调一次

前端命令在 `frontend/` 目录内执行：

- `npm install`
- `npm run dev`：Vite 开发服务器，`/api` 代理到 `http://127.0.0.1:8000`
- `npm run build`：产物在 `frontend/dist/`
- `npm run lint`：oxlint 与 eslint，只检查不改文件；`npm run fix` 自动修复

文档生成器（Python 需装有 python-docx，本机是 `E:\Code\Miniconda3\python.exe`）：

- `python doc/gen/build.py`：重新生成页面原型到 `doc/page-mockups/`
- `python -I .tmp/render_check.py doc/gen`：页面原型的渲染检查
- `python .tmp/rebuild_doc.py`：重新生成产品方案，用 Word 更新并核对目录，导出 PDF

## 代码生成命令

页面原型与产品方案是生成物，不要手改，改生成器后重新生成：

- `python doc/gen/build.py`：生成 `doc/page-mockups/*.html` 与 `index.html`；修改入口是 `doc/gen/pages_*.py`、`doc/gen/common.py`
- `python .tmp/rebuild_doc.py`：生成 `doc/产品方案-体育赛事管理系统的设计与实现.docx` 与 `.pdf`；修改入口是 `doc/gen/doc_content_*.py`

数据库结构用 Django 迁移管理，不手写 SQL 建表：

- `python manage.py makemigrations <应用名>`：模型改动后生成迁移
- `python manage.py migrate`：应用到线上库（经隧道）

## 目录命名实例

- 模块与产物目录用小写连字符：`doc/page-mockups/`、`k8s/` 下的清单按 `mysql.yaml` 这样的小写下划线命名
- 内部目录与文件用小写下划线：`doc/gen/figures/diagrams/`、`apps/accounts/serializers.py`、`frontend/src/views/console/user_manage_view.vue`。Vue 文件同样用 snake_case，代码里的组件名用 PascalCase
- 后端按产品方案 3.3 节的工程结构：`apps/<模块名>/`（如 `apps/accounts/`），公共部分在 `apps/common/`
- 前端：`frontend/src/api/`、`router/`、`stores/`、`utils/`、`layouts/`、`views/portal/`、`views/console/`、`components/`、`styles/`

## 后端约定

- **分层**：视图只做参数校验与序列化，业务规则写在各应用的 `services.py`（如 `AccountService`）。
- **统一响应**：成功用 `OkResponse` 返回数据；失败一律抛异常，由 `apps/common/handlers.py` 生成 `{code, message, data}`。违反业务规则抛 `BusinessError`（409，`data` 带 `reason`），参数不合法抛 DRF 的 `ValidationError`（400）。不要在视图里直接拼失败的响应体。
- **入参校验的提示**：带表单校验的视图继承 `apps/common/views.BaseAPIView` 并声明 `serializer_class`，400 的提示才会写成「学号：…」。
- **接口权限**：视图用 `@require_permission("权限码")` 声明所需权限并挂 `RolePermission`；没有声明权限的视图会被当作配置错误。新增权限码要同时改 `Permission.Codes`、补一条种子迁移，并在前端 `utils/permissions.js` 登记。视图集里各个方法的使用者不同时，按动作声明：`@require_permission(create=…, list=…)`，写法见 `apps/registrations/views.py`。
- **公开接口**：继承 `apps/common/views.PublicAPIView`（不解析 Token，登录类失败的 401 不会被 DRF 降成 403）。视图集里公开与需权限的动作并存时照 `EventViewSet`：按请求方法判断是否公开，不能用 `self.action`（取认证类时它还没有赋值）。
- **路由**：用 `apps/common/routers.py` 的 `build_router` 按方案 6.2 节裁剪详情路由的方法；`@action` 的路径与方法名不同时要写 `url_path`。
- **删除不级联**：外键用 `PROTECT`，删除前由业务逻辑检查关联数据并返回 409。删除账号前的检查只看 `apps/` 下 accounts 以外的模型（`AccountService._linked_data`），新模块的关联自动纳入；第三方应用的记录（如登录令牌）不算业务数据。
- **加锁**：提交报名先取当天的命名锁（`GET_LOCK`）再锁项目行、赛事行；维护比赛项目与删除赛事按「项目行（主键升序）→ 赛事行」的顺序加锁。事务里第一条语句须是加锁读：MySQL 可重复读下，一致性读会停在等锁之前的快照上。命名锁在事务结束之后才释放。
- **查询集**：自定义了 `XxxQuerySet` 要挂成管理器（`objects = XxxQuerySet.as_manager()`）；关联管理器上没有自定义的查询集方法，要写 `Registration.objects.active().filter(item=item)`，不能写 `item.registrations.active()`。
- **导出接口**：成功时直接返回文件（`HttpResponse`），不走统一响应体；出错时仍由异常处理器返回 `{code, message, data}`。
- **查询参数不要叫 `format`**：DRF 把它当成响应格式（`?format=…`），取值不是合法格式时返回 404。
- **赛事状态与报名时间**：保存赛事与定时任务共用 `EventService.auto_status`；「现在能否报名」只由 `Event.registration_state` 判断，接口给出 `registration_open` / `registration_state` / `registration_closed_reason`，前端不另用浏览器时间推算。
- **用户模型**：`AUTH_USER_MODEL` 是 `apps.accounts.User`，表结构只含产品方案 4.2.2 的字段。不要用 `django.contrib.auth` 的登录相关函数，密码用模型上的 `set_password` / `check_password`。
- **Django 自带校验器的提示**：5.2.20 的 `MinimumLengthValidator` 文案与翻译目录对不上，中文环境下输出英文，所以密码策略用的是 `apps/accounts/validators.py` 里的自定义版本。
- **DRF 的 401**：视图没有配置认证类时，DRF 会把 401 改成 403。公开接口继承 `PublicAPIView` 后自带认证头，登录失败的 401 得以保留。

## 前端约定

- 页面按「进哪套界面由角色决定、界面里能做什么由权限决定」：路由用 `meta.roles` 限制角色、用 `meta.permission` 限制权限；侧栏菜单按权限过滤，不按角色写死。
- 外壳组件里用 `<RouterView />` 显示子页面。需要页面跳转的工具模块经 `utils/router_holder.js` 取路由，不要直接引入 `@/router`（会与路由模块互相引用）。
- 样式只用 `styles/theme.css`、`shell.css` 的令牌，不新增颜色值；原型的配色与对比度已按 WCAG 核算。原型里没有的结构样式写在本组件的 `<style scoped>` 里，同样只用令牌。
- 所选对象记在地址栏（如 `?event=`）的页面，导航高亮用 `active-class`，不用 `exact-active-class`（查询串不同时后者不算选中）。
- 列表页遇到「页码超出范围」的 404 要回到第一页重新取（写法见 `user_manage_view.vue` 的 `load`），否则会一直停在「加载失败」。
- 取文件：`request` 在 `responseType: 'blob'` 时返回 axios 的原始响应，用法见 `api/export.js`；`saveBlob` 要过一会儿再释放 Blob 地址，点完就释放会让下载被取消。
- 请求封装把「没有拿到响应」一律提示成网络连接失败。请求还没发出就出错时（例如把 ref 对象直接传进了请求体），页面上的表现也是「网络连接失败」，原始错误在浏览器控制台里。
- 交给接口的值从普通对象或 `.value` 取；前端校验与后端保持同一口径（例如报名开始日期与截止日期可以是同一天）。
- lint 的文本输出经管道后会变空：要读结果就用 JSON 输出（`npx oxlint . --format json`、`npx eslint . --format json`）或看退出码。

## 实施依据与顺序

实施以产品方案为准，开工前先读这几部分：3.3 节（工程结构）、3.4 节（权限控制）、第 4 章（数据库）、第 6 章（接口）、第 7 章（界面，对照 `doc/page-mockups/` 的原型）。功能范围不超出第 2 章的功能点清单。

开发顺序按产品方案第 9 章的五个阶段，每个阶段以表中所列的功能点为验收标准：基础框架与用户权限 → 赛事与报名 → 赛程与成绩 → 公告与联调 → 测试与论文初稿。

**产品方案 v1.3 正在按已实现的代码修订（2026-12-27 起）**：`doc/gen/` 的生成器已改，成稿要等修订做完后重新生成、核对，再与生成器一起提交。定稿之前仓库里的 docx 仍是 v1.2，文档与代码有出入时以代码为准。相对 v1.2 的变化：权限模型为可配置的 RBAC（用户 → 角色 → 权限），方案 3.4 节、权限清单表与第 4、6、7 章按代码更新；数据表增加权限表 `sports_permission`、角色权限表 `sports_role_permission`（共 10 张，方案 4.2.9、4.2.10）；接口增加 `GET /roles`、`GET /permissions`、`PUT /roles/{code}/permissions`（共 45 个）；后台增加「角色权限设置」页（共 17 个页面）；登录与 `/auth/me` 返回的用户对象多一个 `permissions` 字段；功能点增加 F-24，业务规则增加 R-11（管理员账号只能由管理员角色管理；权限调整后下一次请求即生效，管理员角色固定拥有全部权限）。此后文档与代码再出现出入时，以代码为准并及时修订方案。

**第 2 阶段「赛事与报名」的实现与方案 v1.2 的出入（2026-12-27 与用户逐项确认，以代码为准；方案 v1.3 按此修订）**：

- 赛事表多一个可空的 `reg_start`（报名开始时间）。赛事状态既由管理员手动维护，也按日期自动变更：过了结束日期转「已结束」，比赛日期内转「进行中」，到了报名开始时间且未过截止时间由「未开始」转「报名中」，「报名中」过了截止时间转回「未开始」。只做这四种向前的变更；保存赛事时执行同一套规则，之后由定时任务每小时执行。
- 报名时间（R-01）：填了报名开始时间的，须在开始时间之后、截止时间之前才能报；没有填截止时间的不开放报名。
- 报名编号是 `BM` + 提交日期（8 位）+ 当日流水号（至少 3 位），同一天所有赛事共用流水；提交时先取当天的命名锁。
- 提交报名的请求体可带 `unit`（报名时填写的单位，不回写账号）；姓名、学号、联系电话从账号只读带入。
- 限报 2 项按待审核与已通过计数，已驳回的不占名额；一次提交只能报同一赛事的项目。
- 导出接口成功时直接返回 xlsx 文件；出错时仍返回统一响应体。
- 管理员的报名列表可再按关键字（姓名、学号、报名编号）筛选；只有待审核的报名能审核。
- 赛事列表按「进行中 → 报名中 → 未开始 → 已结束」排序。
- 门户首页与后台首页只补了赛事与报名相关的部分（赛事横幅、快速入口、即将开赛；功能入口、报名审核的待审核数），赛程、成绩、公告区块留到后续阶段。报名审核页不做行首的复选框，按方案逐条审核。

## 本机开发环境

2026-12-26 实测，环境变化后更新这里。

- **Python**：用 conda 环境 `sports_event_ms`（`E:\Code\conda-envs\sports_event_ms`，Python 3.12.16，conda-forge 频道），依赖装在里面。不用项目内的 `.venv`。`E:\Code\conda-envs\dsa` 属于另一个项目，不要往里装依赖。conda 的默认频道（Anaconda）要求先接受服务条款才能建环境，条款只能由用户本人接受。
- **MySQL**：本机装有 MySQL Community Server 8.0.46（服务 `MySQL80`，3306），但**不是本项目用的库**，不要动它。项目的库在个人服务器的 k3s 里，本机经 `scripts/db_tunnel.sh` 访问（监听 `127.0.0.1:3307`）。`.env` 从 `.env.example` 复制，密码只放在本地，不入库。
- **Node**：v24.19.0，npm 11.17.0。未安装 docker、pnpm、uv、poetry。
- **浏览器验收**：agent-browser 未全局安装，经 `npx` 取用并指向 Edge，用法见工作区的 agent-browser Skill。它所在的自动化环境会取消一切由页面触发的下载（连 data 地址的也一样），所以「导出后文件落盘」这一步要在用户自己的浏览器里确认；服务端的文件与页面拿到的 Blob 可以分别用 curl 和 openpyxl 核对。
- **走查用的数据**：2026-12-27 的浏览器走查在线上开发库里留下了样例数据（赛事「2027 年校春季田径运动会」「2026 年校冬季长跑赛」、3 个比赛项目、6 条报名）和运动员账号 `walker01` 至 `walker03`。

## 过程文件与文档

- 过程文件放项目根 `.tmp/`（已 gitignore）：检查脚本、mermaid 库、需求文档的提取文本、走查截图、初始管理员密码（`.tmp/initial_admin.txt`）。
- `doc/` 的说明见 `doc/README.md`；页面原型的说明见 `doc/page-mockups/README.md`；线上数据库的部署与运维见 `k8s/README.md`。
