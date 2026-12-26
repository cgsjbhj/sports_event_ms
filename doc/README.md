# doc/：产品方案与页面原型

本项目是毕业设计《体育赛事管理系统的设计与实现》，技术栈 Django + Vue + MySQL。本目录放文档以及文档的生成器；应用代码在项目根下的其他目录（后端 `apps/`、`sports_event_ms/`，前端 `frontend/`），约定见项目根的 `CLAUDE.md`。

产品方案的功能范围以任务书和开题报告为准。这两份依据材料是原始文档，没有随本次迁移移动，仍在迁移前的文档文件夹里。

## 成果

| 文件或目录 | 内容 |
|---|---|
| `产品方案-体育赛事管理系统的设计与实现.docx` | 产品方案（功能需求与技术设计），49 页：功能点、用例与流程、系统架构、类设计、数据库、接口、界面、与依据材料的对照及出入说明 |
| `产品方案-体育赛事管理系统的设计与实现.pdf` | 同一文档的 PDF 版，由 Word 导出 |
| `page-mockups/` | 页面原型，16 个页面加导航页 `index.html`，说明见其中的 `README.md` |
| `gen/` | 以上两项的生成器源码 |

## 目录结构

```
sports_event_ms/               项目根
├── CLAUDE.md                  项目约定、实施依据与开发顺序
├── manage.py                  后端入口；requirements.txt 后端依赖；ruff.toml 静态检查配置
├── apps/                      后端各模块应用：accounts/（用户权限）、common/（公共部分）
├── sports_event_ms/           后端项目配置：settings、urls、wsgi
├── frontend/                  前端工程（Vue 3 + Vite）
├── k8s/                       线上数据库的部署清单与说明
├── scripts/                   数据库隧道、首次部署生成密码等脚本
├── doc/                       文档与文档生成器（本目录）
│   ├── README.md              本说明
│   ├── 产品方案-….docx / .pdf
│   ├── page-mockups/          页面原型产物
│   └── gen/                   生成器源码
│       ├── build.py           页面原型：外壳、页面清单、导航页
│       ├── common.py          页面原型的组件、图标、演示数据
│       ├── pages_*.py         各角色页面
│       ├── design_diagrams.py 设计图（Mermaid 源码与 HTML/CSS 手排图）
│       ├── page_shots.py      页面原型的截图命令
│       ├── doc_content_a/b/c.py  产品方案正文（按「块」组织）
│       ├── build_design_doc.py   产品方案生成器
│       └── figures/           产品方案的插图：diagrams/（设计图）、pages/（页面截图）
└── .tmp/                      过程文件（不入库）：检查脚本、需求文档的提取文本、mermaid 库、留底的旧快照
```

## 重新生成

以下命令都在项目根目录执行。Python 用装有 python-docx 的解释器（本机是 `E:\Code\Miniconda3\python.exe`）。

```bash
python doc/gen/build.py                               # 页面原型 -> doc/page-mockups/
python doc/gen/build_design_doc.py                    # 产品方案 -> doc/（插图取自 doc/gen/figures/；目录需在 Word 里更新域）
python .tmp/rebuild_doc.py                            # 产品方案一条龙：生成、读回核对、用 Word 更新并核对目录、导出 PDF 并复制到 doc/
```

改了设计图之后重新出图（写出 HTML，用无头 Edge 截图，逐条核对后裁边，再更新 `doc/gen/figures/diagrams/`；任何一步失败都会停止，不会用错误页覆盖已有的图）：

```bash
python .tmp/render_diagrams.py
```

改了页面原型之后重新截图（先用 `python doc/gen/build.py` 重新生成原型）：

```bash
python doc/gen/page_shots.py .tmp/shots_cmds.json
npx --yes agent-browser --session mockups --executable-path "<msedge.exe 路径>" --allow-file-access set viewport 1440 900
npx --yes agent-browser --session mockups batch --json < .tmp/shots_cmds.json
```

`mermaid.min.js` 在 `.tmp/mermaid/`，取自 npm 包 `mermaid` 的 `dist/mermaid.min.js`，下载后已与 npm 登记的 SHA-512 比对。删掉后需要重新下载并校验。

## 两点约定

- **范围**：功能点只覆盖任务书和开题报告写明的内容，或由写明的内容直接推出、为使其可运行所必需的内容。产品方案第 10 章逐条列出了与材料的出入。
- **数据库**：材料写明的是 MySQL，本项目用 MySQL 8.0，不使用 SQLite，与材料一致。数据库与账号与其他项目隔离，要求见产品方案 3.5 节。
