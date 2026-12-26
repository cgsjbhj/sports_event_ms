# sports_event_ms

体育赛事管理系统（毕业设计）。仓内目前有文档与文档的生成器（`doc/`），应用代码尚未建立。

## 定位与技术栈

面向校园及群众性体育赛事的管理系统，B/S 架构、前后端分离。功能范围以 `doc/产品方案-体育赛事管理系统的设计与实现.docx` 第 2 章的功能点清单为准，共六个模块：用户权限、赛事管理、运动员报名、赛程管理、成绩管理、公告。

- 后端：Python 3.12、Django 5.2 LTS、Django REST framework
- 前端：Vue 3、Vue Router、Pinia、Axios
- 数据库：MySQL 8.0（InnoDB，utf8mb4），与依据材料一致。不使用 SQLite；数据库与账号与其他项目隔离，要求见产品方案 3.5 节

## 基线分支

`main`；功能分支 `feature/<主题>`，修复分支 `fix/<主题>`。

## 构建·测试·lint 命令

应用代码尚未建立。建立后在这里登记实际命令（后端的运行、测试、lint，前端的 dev、build、lint），不要留空。

目前可在项目根目录执行的命令（Python 需装有 python-docx）：

- `python doc/gen/build.py`：重新生成页面原型到 `doc/page-mockups/`
- `python -I .tmp/render_check.py doc/gen`：页面原型的渲染检查
- `python .tmp/rebuild_doc.py`：重新生成产品方案，用 Word 更新并核对目录，导出 PDF

## 代码生成命令

页面原型与产品方案是生成物，不要手改，改生成器后重新生成：

- `python doc/gen/build.py`：生成 `doc/page-mockups/*.html` 与 `index.html`；修改入口是 `doc/gen/pages_*.py`、`doc/gen/common.py`
- `python .tmp/rebuild_doc.py`：生成 `doc/产品方案-体育赛事管理系统的设计与实现.docx` 与 `.pdf`；修改入口是 `doc/gen/doc_content_*.py`
- 应用代码的生成命令（如 Django 的迁移命令）待代码建立后登记

## 目录命名实例

- 模块与产物目录用小写连字符：`doc/page-mockups/`
- 内部目录与文件用小写下划线：`doc/gen/figures/diagrams/`、`doc/gen/pages_admin_a.py`
- 应用代码沿用产品方案 3.3 节的工程结构：后端 `apps/<模块名>/`（如 `apps/accounts/`，模块名小写下划线），前端 `src/views/portal/`、`src/views/console/`

## 实施依据与顺序

实施以产品方案为准，开工前先读这几部分：3.3 节（工程结构）、3.4 节（权限控制）、第 4 章（数据库）、第 6 章（接口）、第 7 章（界面，对照 `doc/page-mockups/` 的原型）。功能范围不超出第 2 章的功能点清单。

开发顺序按产品方案第 9 章的五个阶段，每个阶段以表中所列的功能点为验收标准：基础框架与用户权限 → 赛事与报名 → 赛程与成绩 → 公告与联调 → 测试与论文初稿。

## 开发约定

- 数据库连接取自环境变量，不写进代码。本项目的库和账号与其他项目隔离（产品方案 3.5 节）；不要连接或改动其他项目的数据库服务器。
- 注释、docstring、文档用中文；技术术语与代码标识用英文。
- AI 生成标识：无专项约定，注释与 docstring 保持与文件语境一致即可。
- 建立应用代码时，同步把上面的「构建·测试·lint 命令」「代码生成命令」改为实际命令。

## 本机开发环境

2026-12-26 实测，环境变化后更新这里。

- **MySQL**：本机装有 MySQL Community Server 8.0.46，Windows 服务名 `MySQL80`，监听 3306。为本项目新建库和账号是对数据库的变更，执行前须经用户确认；不要动这个实例上属于其他项目的库。
- **Python**：产品方案选定 3.12。本机是 3.12 的现成解释器有 conda 环境 `py312`（`E:\Code\Miniconda3\envs\py312\python.exe`，3.12.13，自带 venv 与 pip，未装 Django）；`E:\Code\conda-envs\dsa` 属于另一个项目，不要往里装依赖。Miniconda base（`E:\Code\Miniconda3\python.exe`）和 `C:\Python314` 都是 3.14。建议用 `py312` 为本项目单独建虚拟环境。
- **Node**：v24.19.0，npm 11.17.0。未安装 docker、pnpm、uv、poetry。

## 过程文件与文档

- 过程文件放项目根 `.tmp/`（已 gitignore）：检查脚本、mermaid 库、需求文档的提取文本。
- `doc/` 的说明见 `doc/README.md`；页面原型的说明见 `doc/page-mockups/README.md`。
