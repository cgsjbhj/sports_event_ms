# sports_event_ms：体育赛事管理系统

毕业设计《体育赛事管理系统的设计与实现》。B/S 架构、前后端分离：后端 Django 5.2 LTS + Django REST framework，前端 Vue 3，数据库 MySQL 8.0。

**当前状态**：用户权限、赛事与报名、赛程与成绩、公告四个模块的前后端已实现（2026-12-28）。

## 目录

| 路径 | 内容 |
|---|---|
| `apps/`、`sports_event_ms/`、`manage.py` | 后端：各模块应用、项目配置与入口 |
| `frontend/` | 前端工程（Vue 3 + Vite） |
| `doc/产品方案-体育赛事管理系统的设计与实现.docx`、`.pdf` | 产品方案：功能点、系统架构、数据库、接口、界面，以及与依据材料的对照 |
| `doc/page-mockups/` | 页面原型 17 页，入口是 `index.html` |
| `k8s/` | 部署清单与说明：MySQL、应用、访问入口、自动发布 |
| `scripts/` | 数据库隧道等开发脚本 |

`doc/` 的说明见 `doc/README.md`。
