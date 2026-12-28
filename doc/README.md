# doc/：产品方案与页面原型

本项目是毕业设计《体育赛事管理系统的设计与实现》，技术栈 Django + Vue + MySQL。本目录放产品方案与页面原型；应用代码在项目根下的其他目录（后端 `apps/`、`sports_event_ms/`，前端 `frontend/`）。

产品方案的功能范围以任务书和开题报告为准。这两份依据材料是原始文档，不在仓库里。

## 成果

| 文件或目录 | 内容 |
|---|---|
| `产品方案-体育赛事管理系统的设计与实现.docx` | 产品方案（功能需求与技术设计），v1.3，54 页：功能点、用例与流程、系统架构、类设计、数据库、接口、界面、与依据材料的对照及出入说明 |
| `产品方案-体育赛事管理系统的设计与实现.pdf` | 同一文档的 PDF 版，由 Word 导出 |
| `page-mockups/` | 页面原型，17 个页面加导航页 `index.html`，说明见其中的 `README.md` |

## 目录结构

```
sports_event_ms/               项目根
├── manage.py                  后端入口；requirements.txt 后端依赖；ruff.toml 静态检查配置
├── apps/                      后端各模块应用：accounts/（用户权限）、events/（赛事）、registrations/（报名）、
│                              schedules/（赛程）、results/（成绩）、notices/（公告）、exports/（导出）、common/（公共部分）
├── sports_event_ms/           后端项目配置：settings、urls、wsgi
├── frontend/                  前端工程（Vue 3 + Vite）
├── k8s/                       线上数据库的部署清单与说明
├── scripts/                   数据库隧道、首次部署生成密码等脚本
└── doc/                       文档（本目录）
    ├── README.md              本说明
    ├── 产品方案-….docx / .pdf
    └── page-mockups/          页面原型
```

## 两点约定

- **范围**：功能点只覆盖任务书和开题报告写明的内容，或由写明的内容直接推出、为使其可运行所必需的内容。产品方案第 10 章逐条列出了与材料的出入。
- **数据库**：材料写明的是 MySQL，本项目用 MySQL 8.0，不使用 SQLite，与材料一致。数据库与账号与其他项目隔离，要求见产品方案 3.5 节。
