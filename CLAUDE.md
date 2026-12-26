# sports_event_ms

体育赛事管理系统（毕业设计）。后端在仓根（Django），前端在 `frontend/`，文档与文档生成器在 `doc/`。第 1 阶段「基础框架与用户权限」的代码已提交在 `main`。

## 定位与技术栈

面向校园及群众性体育赛事的管理系统，B/S 架构、前后端分离。功能范围以 `doc/产品方案-体育赛事管理系统的设计与实现.docx` 第 2 章的功能点清单为准，共六个模块：用户权限、赛事管理、运动员报名、赛程管理、成绩管理、公告。

- 后端：Python 3.12、Django 5.2 LTS、Django REST framework，认证用 djangorestframework-simplejwt（Token）
- 前端：Vue 3（JavaScript，不上 TypeScript）、Vite、Vue Router、Pinia、Axios
- 数据库：MySQL 8.0（InnoDB，utf8mb4），与依据材料一致，不使用 SQLite。**库部署在个人的线上服务器上**（k3s 命名空间 `sports-event-ms`），本机不建库；账号只授权本库与测试库，见 `k8s/README.md`
- 权限模型：RBAC（用户 → 角色 → 权限）。三个内置角色，每个用户只属一个角色；角色的权限可在后台配置，管理员角色固定拥有全部权限

## 基线分支

`main`；功能分支 `feature/<主题>`，修复分支 `fix/<主题>`。

## 构建·测试·lint 命令

后端命令在项目根执行，解释器用 conda 环境 `sports_event_ms`，并带上 `PYTHONUTF8=1`（否则中文输出乱码）。连库的命令（runserver、migrate、test）执行前要先起隧道：`bash scripts/db_tunnel.sh`，另开一个终端保持运行。

- 运行：`python manage.py runserver 127.0.0.1:8000`
- 测试：`python manage.py test apps`。Django 在线上 MySQL 上单独建测试库 `test_sports_event_ms`，跑完即删，不碰正式库
- lint：`python -m ruff check .`；格式检查：`python -m ruff format --check .`（范围见 `ruff.toml`，不含 `doc/gen`）
- 系统检查：`python manage.py check`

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
- **接口权限**：视图用 `@require_permission("权限码")` 声明所需权限并挂 `RolePermission`；没有声明权限的视图会被当作配置错误。新增权限码要同时改 `Permission.Codes`、补一条种子迁移，并在前端 `utils/permissions.js` 登记。
- **用户模型**：`AUTH_USER_MODEL` 是 `apps.accounts.User`，表结构只含产品方案 4.2.2 的字段。不要用 `django.contrib.auth` 的登录相关函数，密码用模型上的 `set_password` / `check_password`。
- **Django 自带校验器的提示**：5.2.20 的 `MinimumLengthValidator` 文案与翻译目录对不上，中文环境下输出英文，所以密码策略用的是 `apps/accounts/validators.py` 里的自定义版本。
- **DRF 的 401**：视图没有配置认证类时，DRF 会把 401 改成 403。公开接口要返回 401 的，见 `apps/accounts/views.py` 里 `_PublicView.get_authenticate_header` 的做法。

## 前端约定

- 页面按「进哪套界面由角色决定、界面里能做什么由权限决定」：路由用 `meta.roles` 限制角色、用 `meta.permission` 限制权限；侧栏菜单按权限过滤，不按角色写死。
- 外壳组件里用 `<RouterView />` 显示子页面。需要页面跳转的工具模块经 `utils/router_holder.js` 取路由，不要直接引入 `@/router`（会与路由模块互相引用）。
- 样式只用 `styles/theme.css`、`shell.css` 的令牌，不新增颜色值；原型的配色与对比度已按 WCAG 核算。

## 实施依据与顺序

实施以产品方案为准，开工前先读这几部分：3.3 节（工程结构）、3.4 节（权限控制）、第 4 章（数据库）、第 6 章（接口）、第 7 章（界面，对照 `doc/page-mockups/` 的原型）。功能范围不超出第 2 章的功能点清单。

开发顺序按产品方案第 9 章的五个阶段，每个阶段以表中所列的功能点为验收标准：基础框架与用户权限 → 赛事与报名 → 赛程与成绩 → 公告与联调 → 测试与论文初稿。

**与产品方案 v1.2 的出入（2026-12-26 用户决定，代码先行，方案待修订到 v1.3）**：权限模型从「三个固定角色、权限写死」改为可配置的 RBAC。相对 v1.2：数据表增加权限表 `sports_permission`、角色权限表 `sports_role_permission`（共 10 张）；接口增加 `GET /roles`、`GET /permissions`、`PUT /roles/{code}/permissions`（共 45 个）；后台增加「角色权限设置」页（共 17 个页面）；登录与 `/auth/me` 返回的用户对象多一个 `permissions` 字段。另有一条规则：管理员账号只能由管理员角色管理，别的角色即使被授予「用户账号管理」也不能新增、修改、删除管理员账号或把账号设为管理员。文档修订完成前，这几处以代码为准。

## 本机开发环境

2026-12-26 实测，环境变化后更新这里。

- **Python**：用 conda 环境 `sports_event_ms`（`E:\Code\conda-envs\sports_event_ms`，Python 3.12.16，conda-forge 频道），依赖装在里面。不用项目内的 `.venv`。`E:\Code\conda-envs\dsa` 属于另一个项目，不要往里装依赖。conda 的默认频道（Anaconda）要求先接受服务条款才能建环境，条款只能由用户本人接受。
- **MySQL**：本机装有 MySQL Community Server 8.0.46（服务 `MySQL80`，3306），但**不是本项目用的库**，不要动它。项目的库在个人服务器的 k3s 里，本机经 `scripts/db_tunnel.sh` 访问（监听 `127.0.0.1:3307`）。`.env` 从 `.env.example` 复制，密码只放在本地，不入库。
- **Node**：v24.19.0，npm 11.17.0。未安装 docker、pnpm、uv、poetry。
- **浏览器验收**：agent-browser 未全局安装，经 `npx` 取用并指向 Edge，用法见工作区的 agent-browser Skill。

## 过程文件与文档

- 过程文件放项目根 `.tmp/`（已 gitignore）：检查脚本、mermaid 库、需求文档的提取文本、走查截图、初始管理员密码（`.tmp/initial_admin.txt`）。
- `doc/` 的说明见 `doc/README.md`；页面原型的说明见 `doc/page-mockups/README.md`；线上数据库的部署与运维见 `k8s/README.md`。
