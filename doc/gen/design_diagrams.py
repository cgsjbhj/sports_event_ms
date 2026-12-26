# -*- coding: utf-8 -*-
"""产品方案用的设计图。

流程、类、E-R、时序图用 Mermaid 渲染；架构图、部署图对版面要求高，用 HTML/CSS 手工排版。
每张图写成一个引用本地 mermaid.min.js 的 HTML，再用无头浏览器以 2 倍像素密度整页截图成 PNG。

用法（在项目根目录执行）：python doc/gen/design_diagrams.py <HTML 输出目录> <mermaid.min.js 相对路径> [commands.json]
HTML 输出目录下每个 id 一个 .html（临时文件）；commands.json 是 agent-browser batch 命令（打开 + 等待 + 整页截图），
截图写入 doc/gen/figures/diagrams/<id>.png，供 build_design_doc.py 插图。
mermaid.min.js 取自 npm 包 mermaid 的 dist/mermaid.min.js，下载后须与 npm 登记的 SHA-512 比对。"""
import html
import json
import os
import sys

# (id, 图题, 类型)。序号即文档中的图序。
DIAGRAMS = [
    ('func_structure', '功能结构图', 'html'),
    ('usecase', '用例图', 'flowchart'),
    ('architecture', '系统架构图', 'html'),
    ('class_model_user', '用户与赛事数据模型类图', 'class'),
    ('class_model_entry', '报名、赛程与成绩数据模型类图', 'class'),
    ('class_service', '业务逻辑与接口类图', 'class'),
    ('class_frontend', '前端类图', 'class'),
    ('er', '实体关系图（E-R）', 'er'),
    ('flow_registration', '报名与审核流程图', 'flowchart'),
    ('flow_result', '成绩录入与发布流程图', 'flowchart'),
    ('seq_result', '成绩录入时序图', 'sequence'),
    ('deployment', '部署图', 'html'),
]

CODE = {}

# 功能结构：六个模块及各自的功能点（与文档「功能点清单」一致）
FUNC_TREE = [
    ('用户权限', ['用户注册', '用户登录', '身份校验', '账号维护与权限分配']),
    ('赛事管理', ['赛事发布 / 修改 / 删除', '比赛项目维护', '赛事浏览']),
    ('运动员报名', ['在线填报与选择项目', '提交报名申请', '报名审核', '我的报名']),
    ('赛程管理', ['赛程编排', '赛程发布', '赛程查询']),
    ('成绩管理', ['成绩录入', '自动排名', '确认发布', '成绩查询', '成绩导出']),
    ('公告', ['公告发布 / 修改 / 删除', '公告浏览']),
    ('数据导出', ['报名表导出', '赛程表导出']),
]


def func_html():
    cols = ''.join(
        f'<div class="tcol"><div class="node mod">{m}</div><div class="fns">'
        + ''.join(f'<div class="fn">{f}</div>' for f in fs) + '</div></div>' for m, fs in FUNC_TREE)
    n = len(FUNC_TREE)
    return (f'<div class="node root">体育赛事管理系统</div>'
            f'<div class="tree" style="grid-template-columns:repeat({n},1fr);--half:calc(100% / {2 * n})">{cols}</div>')

CODE['usecase'] = '''flowchart LR
  ATH["运动员"]
  AUD["观众（未登录）"]
  JDG["裁判"]
  ADM["管理员"]
  subgraph SYS["体育赛事管理系统"]
    direction LR
    U1(["用户注册 / 登录"])
    U2(["浏览赛事与比赛项目"])
    U3(["查看赛程"])
    U4(["查看公告"])
    U5(["在线报名"])
    U6(["查看我的报名"])
    U7(["查询个人成绩"])
    U8(["查询已发布成绩"])
    U9(["查看执裁赛程"])
    U10(["录入与提交成绩"])
    U11(["赛事与比赛项目维护"])
    U12(["报名审核"])
    U13(["赛程编排与发布"])
    U14(["成绩确认发布与撤回"])
    U15(["成绩与数据导出"])
    U16(["用户与权限管理"])
    U17(["公告管理"])
  end
  ATH --- U1
  ATH --- U2
  ATH --- U3
  ATH --- U4
  ATH --- U5
  ATH --- U6
  ATH --- U7
  AUD --- U2
  AUD --- U3
  AUD --- U4
  AUD --- U8
  U9 --- JDG
  U10 --- JDG
  U4 --- JDG
  U11 --- ADM
  U12 --- ADM
  U13 --- ADM
  U14 --- ADM
  U15 --- ADM
  U16 --- ADM
  U17 --- ADM
  U1 --- ADM
  classDef actor fill:#256abf,stroke:#256abf,color:#fff
  class ATH,AUD,JDG,ADM actor'''

CODE['class_model_user'] = '''classDiagram
  direction LR
  class Role {
    <<数据模型>>
    +bigint id
    +varchar code
    +varchar name
  }
  class User {
    <<数据模型>>
    +bigint id
    +bigint role_id
    +varchar username
    +varchar real_name
    +varchar unit
    +tinyint status
    +check_password(raw) bool
    +has_role(code) bool
  }
  class Event {
    <<数据模型>>
    +bigint id
    +varchar name
    +date start_date
    +date end_date
    +varchar status
  }
  class EventItem {
    <<数据模型>>
    +bigint id
    +bigint event_id
    +varchar name
    +varchar group_name
    +varchar rank_rule
    +varchar unit
    +int max_entries
    +is_full() bool
  }
  class Notice {
    <<数据模型>>
    +bigint id
    +bigint event_id
    +varchar title
    +tinyint is_top
    +varchar status
  }
  Role "1" --> "*" User : role_id
  Event "1" --> "*" EventItem : event_id
  Event "0..1" --> "*" Notice : event_id'''

CODE['class_model_entry'] = '''classDiagram
  direction LR
  class User["User"] {
    <<见图 5-1>>
  }
  class EventItem["EventItem"] {
    <<见图 5-1>>
  }
  class Registration {
    <<数据模型>>
    +bigint id
    +varchar reg_no
    +bigint item_id
    +bigint user_id
    +varchar status
    +varchar review_remark
  }
  class Schedule {
    <<数据模型>>
    +bigint id
    +varchar schedule_no
    +bigint item_id
    +bigint judge_id
    +datetime start_time
    +varchar status
    +bool published
    +varchar result_status
  }
  class Result {
    <<数据模型>>
    +bigint id
    +bigint schedule_id
    +bigint registration_id
    +decimal score
    +int rank
    +int points
    +varchar remark
  }
  User "1" --> "*" Registration : user_id
  EventItem "1" --> "*" Registration : item_id
  EventItem "1" --> "*" Schedule : item_id
  User "0..1" --> "*" Schedule : judge_id
  Schedule "1" --> "*" Result : schedule_id
  Registration "1" --> "0..1" Result'''

CODE['class_service'] = '''classDiagram
  direction LR
  class RolePermission {
    <<权限类>>
    +has_permission(request, view) bool
  }
  class AuthView {
    <<接口>>
    +post(request)
  }
  class RegistrationViewSet {
    <<接口>>
    +list(request)
    +create(request)
    +review(request)
  }
  class ScheduleViewSet {
    <<接口>>
    +list(request)
    +create(request)
    +publish(request)
  }
  class ResultViewSet {
    <<接口>>
    +list(request)
    +enter(request)
    +publish(request)
    +revoke(request)
  }
  class ExportView {
    <<接口>>
    +get(request)
  }
  class RegistrationService {
    <<业务逻辑>>
    +submit(user_id, item_ids)
    +review(reg_id, approved, remark)
  }
  class ScheduleService {
    <<业务逻辑>>
    +arrange(item_id, data)
    +publish(schedule_id)
  }
  class ResultService {
    <<业务逻辑>>
    +enter(schedule_id, rows)
    +rank(schedule_id)
    +publish(schedule_id)
    +revoke(schedule_id)
  }
  class ExportService {
    <<业务逻辑>>
    +results(event_id)
    +registrations(event_id)
    +schedules(event_id)
  }
  class Registration["Registration"]
  class Schedule["Schedule"]
  class Result["Result"]
  class User["User"]
  class EventItem["EventItem"]
  AuthView ..> User
  RegistrationViewSet ..> RegistrationService
  ScheduleViewSet ..> ScheduleService
  ResultViewSet ..> ResultService
  ResultViewSet ..> ExportService
  ExportView ..> ExportService
  ResultViewSet ..> RolePermission : 后台接口统一挂载
  RegistrationService ..> Registration
  RegistrationService ..> EventItem
  ScheduleService ..> Schedule
  ScheduleService ..> EventItem
  ResultService ..> Result
  ResultService ..> Schedule
  ExportService ..> Result
  RolePermission ..> User'''

CODE['class_frontend'] = '''classDiagram
  direction TB
  class router {
    <<路由>>
    +RouteRecord[] routes
    +string[] metaRoles
    +beforeEach(to, from)
  }
  class authStore {
    <<状态管理>>
    +string token
    +string role
    +UserProfile profile
    +login(username, password)
    +logout()
    +hasRole(role) bool
  }
  class api {
    <<接口模块>>
    +authApi
    +eventApi
    +registrationApi
    +scheduleApi
    +resultApi
    +userApi
    +noticeApi
  }
  class httpClient {
    <<请求封装>>
    +interceptors.request attachToken
    +interceptors.response handleError
    +get(url, params)
    +post(url, data)
    +put(url, data)
    +delete(url)
  }
  class PortalPages["门户页面<br/>登录、注册、首页、赛事中心、在线报名、<br/>我的赛程、成绩查询"]
  class ConsolePages["控制台页面<br/>裁判 2 页、管理员 7 页"]
  router ..> authStore : 守卫读取登录态与角色
  PortalPages ..> router
  ConsolePages ..> router
  PortalPages ..> api
  ConsolePages ..> api
  authStore ..> api : 登录、注册、获取当前用户
  api ..> httpClient
  httpClient ..> authStore : 读取 Token，登录失效时清除'''

CODE['er'] = '''erDiagram
  ROLE ||--o{ USER : "拥有"
  USER ||--o{ REGISTRATION : "报名"
  EVENT ||--o{ EVENT_ITEM : "包含"
  EVENT ||--o{ NOTICE : "关联"
  EVENT_ITEM ||--o{ REGISTRATION : "被报名"
  EVENT_ITEM ||--o{ SCHEDULE : "编排为"
  USER ||--o{ SCHEDULE : "担任录入裁判"
  SCHEDULE ||--o{ RESULT : "产生"
  REGISTRATION ||--o| RESULT : "对应"
  ROLE {
    bigint id PK "主键"
    varchar code UK "角色编码"
    varchar name "角色名称"
  }
  USER {
    bigint id PK "主键"
    bigint role_id FK "角色"
    varchar username UK "登录名"
    varchar real_name "姓名"
    varchar unit "学院或单位"
    tinyint status "状态"
  }
  EVENT {
    bigint id PK "主键"
    varchar name "赛事名称"
    date start_date "开始日期"
    date end_date "结束日期"
    varchar status "状态"
  }
  EVENT_ITEM {
    bigint id PK "主键"
    bigint event_id FK "所属赛事"
    varchar name "项目名称"
    varchar group_name "组别"
    varchar rank_rule "排名规则"
    varchar unit "成绩单位 秒/米"
    int max_entries "限报人数"
  }
  REGISTRATION {
    bigint id PK "主键"
    varchar reg_no UK "报名编号"
    bigint item_id FK "报名项目"
    bigint user_id FK "报名人"
    varchar status "状态"
  }
  SCHEDULE {
    bigint id PK "主键"
    varchar schedule_no UK "赛程编号"
    bigint item_id FK "比赛项目"
    bigint judge_id FK "录入裁判"
    datetime start_time "开始时间"
    varchar status "比赛状态"
    tinyint published "赛程是否发布"
    varchar result_status "成绩状态"
  }
  RESULT {
    bigint id PK "主键"
    bigint schedule_id FK "所属赛程"
    bigint registration_id FK "对应报名"
    decimal score "成绩"
    int rank "名次"
    int points "得分"
    varchar remark "备注 正常/弃权/犯规"
  }
  NOTICE {
    bigint id PK "主键"
    bigint event_id FK "关联赛事"
    varchar title "标题"
    tinyint is_top "是否置顶"
    varchar status "状态"
  }'''

CODE['flow_registration'] = '''flowchart TD
  A(["开始"]) --> B["运动员登录"]
  B --> C["浏览赛事与比赛项目"]
  C --> D["选择项目并填写个人信息"]
  D --> E{"校验：是否在报名时间内、<br/>项目是否满员、限报项数、是否重复报名"}
  E -- 不通过 --> D
  E -- 通过 --> F["提交报名申请<br/>状态 = 待审核"]
  F --> G["管理员在报名审核中处理"]
  G --> H{"审核结果"}
  H -- 通过 --> I["状态 = 已通过<br/>可编入赛程"]
  H -- 驳回 --> J["状态 = 已驳回<br/>填写审核意见"]
  I --> K(["结束"])
  J --> K'''

CODE['flow_result'] = '''flowchart TD
  A(["开始"]) --> B["裁判查看执裁赛程"]
  B --> C["选择已结束的赛程"]
  C --> D["录入该赛程运动员的成绩"]
  D --> E["系统按项目排名规则<br/>自动计算名次与得分"]
  E --> F{"裁判核对"}
  F -- 有误 --> D
  F -- 无误 --> G["提交成绩<br/>状态 = 待发布"]
  G --> H["管理员确认发布<br/>状态 = 已发布"]
  H --> I["运动员、观众可查询<br/>管理员可导出"]
  I --> J{"需要更正？"}
  J -- 是 --> K["管理员撤回<br/>状态 = 已撤回"]
  K --> D
  J -- 否 --> L(["结束"])'''

CODE['seq_result'] = '''sequenceDiagram
  autonumber
  actor J as 裁判
  participant V as 前端
  participant A as 接口层
  participant S as ResultService
  participant DB as MySQL
  J->>V: 打开执裁赛程，选择待录入的赛程
  V->>A: GET /schedules/{id}/results
  A->>A: 校验登录与裁判角色
  A->>S: 查询报名名单与已录成绩
  S->>DB: 查询 registration、result
  DB-->>S: 名单与成绩
  S-->>A: 返回数据
  A-->>V: JSON
  J->>V: 录入成绩并提交
  V->>A: POST /schedules/{id}/results
  A->>A: 校验登录与裁判角色
  A->>S: enter() 校验人数并写入成绩
  S->>DB: 事务：写入 result
  S->>S: rank() 计算名次与得分
  S->>DB: 事务：更新名次与得分
  S-->>A: 成功
  A-->>V: 200 OK
  Note over J,DB: 提交后赛程状态为待发布，由管理员确认后对外发布'''

CONFIG = '''mermaid.initialize({
  startOnLoad: true,
  theme: 'base',
  fontFamily: '"Microsoft YaHei UI","Microsoft YaHei","Segoe UI",sans-serif',
  themeVariables: {
    fontSize: '16px',
    primaryColor: '#e8f0fb', primaryBorderColor: '#256abf', primaryTextColor: '#1b2333',
    lineColor: '#626b7c', secondaryColor: '#fdf1ea', tertiaryColor: '#f4f6fa',
    clusterBkg: '#f4f6fa', clusterBorder: '#9aa5b4', edgeLabelBackground: '#ffffff',
    actorBkg: '#e8f0fb', actorBorder: '#256abf', actorTextColor: '#1b2333',
    signalColor: '#1b2333', signalTextColor: '#1b2333',
    labelBoxBkgColor: '#e8f0fb', labelBoxBorderColor: '#256abf', labelTextColor: '#1b2333',
    loopTextColor: '#1b2333', noteBkgColor: '#fdf1ea', noteBorderColor: '#eb6834', noteTextColor: '#1b2333',
    sequenceNumberColor: '#ffffff'
  },
  flowchart: { useMaxWidth: false, htmlLabels: true, curve: 'basis', nodeSpacing: 28, rankSpacing: 36, padding: 8 },
  er: { useMaxWidth: false, diagramPadding: 12, entityPadding: 10, minEntityWidth: 90 },
  class: { useMaxWidth: false, diagramPadding: 12 },
  sequence: { useMaxWidth: false, diagramMarginX: 12, diagramMarginY: 8, actorMargin: 24, width: 120, height: 38, boxMargin: 6, messageMargin: 18 }
});'''

# ---------------------------------------------------------------- HTML/CSS 手排的图
BASE_CSS = '''html,body{margin:0;padding:0;background:#fff}
body{font-family:"Microsoft YaHei UI","Microsoft YaHei","Segoe UI",sans-serif;color:#1b2333}
#d{display:inline-block;padding:16px;box-sizing:content-box}
.layer{border:1px solid #9aa5b4;background:#f4f6fa;border-radius:6px;padding:10px 12px}
.lname{font-size:14px;font-weight:600;color:#4a5568;margin-bottom:8px}
.lname small{font-weight:400;margin-left:6px}
.nodes{display:grid;gap:8px}
.node{background:#fff;border:1px solid #256abf;border-radius:4px;padding:10px 8px;text-align:center;font-size:15px;line-height:1.45}
.node small{display:block;color:#626b7c;font-size:12px}
.node.cy{border-radius:14px / 10px}
.link{display:flex;flex-direction:column;align-items:center;height:44px}
.link span{background:#fff;border:1px solid #c3c8d4;border-radius:4px;padding:1px 8px;font-size:13px;color:#4a5568}
.link i{flex:1;width:0;border-left:2px solid #626b7c;position:relative}
.link i::after{content:"";position:absolute;bottom:-1px;left:-5px;border:5px solid transparent;border-top:7px solid #626b7c}
.box{border:1px solid #9aa5b4;border-radius:6px;padding:10px 12px;background:#f4f6fa}
.cols{display:grid;grid-template-columns:1fr 1.6fr;gap:10px}
.node.root{width:240px;margin:0 auto;border-color:#256abf;background:#256abf;color:#fff;font-weight:600}
.node.root::after{content:"";display:block;width:0;height:14px;margin:8px auto -18px;border-left:1px solid #9aa5b4}
.tree{display:grid;gap:8px;position:relative;padding-top:22px}
.tree::before{content:"";position:absolute;top:8px;left:var(--half);right:var(--half);border-top:1px solid #9aa5b4}
.tcol{position:relative}
.tcol::before{content:"";position:absolute;top:-14px;left:50%;height:14px;border-left:1px solid #9aa5b4}
.node.mod{background:#e8f0fb;font-weight:600}
.fns{margin:8px 0 0 10px;padding-left:9px;border-left:1px solid #9aa5b4;display:flex;flex-direction:column;gap:6px}
.fn{position:relative;background:#fff;border:1px solid #c3c8d4;border-radius:4px;padding:7px 4px;text-align:center;font-size:14px;line-height:1.35}
.fn::before{content:"";position:absolute;left:-10px;top:50%;width:9px;border-top:1px solid #9aa5b4}'''

ARCH_HTML = '''<div class="layer"><div class="lname">用户层</div><div class="nodes" style="grid-template-columns:repeat(3,1fr)">
  <div class="node">运动员 / 观众<small>浏览器</small></div><div class="node">裁判<small>浏览器</small></div><div class="node">管理员<small>浏览器</small></div></div></div>
<div class="link"><span>HTTPS / JSON</span><i></i></div>
<div class="layer"><div class="lname">前端表示层<small>Vue 3 单页应用</small></div><div class="nodes" style="grid-template-columns:repeat(4,1fr)">
  <div class="node">页面与组件<small>门户（前台）/ 控制台（后台）</small></div><div class="node">路由与权限守卫<small>Vue Router</small></div>
  <div class="node">状态管理<small>登录态与角色</small></div><div class="node">请求封装<small>Axios</small></div></div></div>
<div class="link"><span>REST API（JSON）</span><i></i></div>
<div class="layer"><div class="lname">接口层<small>Django REST framework</small></div><div class="nodes" style="grid-template-columns:repeat(3,1fr)">
  <div class="node">认证<small>Token</small></div><div class="node">权限类<small>按角色校验</small></div><div class="node">视图集与序列化器<small>ViewSet / Serializer</small></div></div></div>
<div class="link"><span>调用</span><i></i></div>
<div class="layer"><div class="lname">业务逻辑层<small>Django 应用</small></div><div class="nodes" style="grid-template-columns:repeat(7,1fr)">
  <div class="node">用户权限</div><div class="node">赛事管理</div><div class="node">运动员报名</div><div class="node">赛程管理</div>
  <div class="node">成绩管理</div><div class="node">公告</div><div class="node">数据导出</div></div></div>
<div class="link"><span>ORM</span><i></i></div>
<div class="layer"><div class="lname">数据访问层</div><div class="nodes" style="grid-template-columns:1fr"><div class="node">Django ORM + MySQL 驱动</div></div></div>
<div class="link"><span>SQL</span><i></i></div>
<div class="layer"><div class="lname">数据层</div><div class="nodes" style="grid-template-columns:1fr"><div class="node cy">MySQL 8.0<small>独立数据库与独立账号</small></div></div></div>'''

DEPLOY_HTML = '''<div class="layer"><div class="lname">客户端（浏览器）</div><div class="nodes" style="grid-template-columns:repeat(3,1fr)">
  <div class="node">运动员 / 观众</div><div class="node">裁判</div><div class="node">管理员</div></div></div>
<div class="link"><span>HTTPS / JSON</span><i></i></div>
<div class="layer"><div class="lname">应用服务器</div>
  <div class="node" style="margin-bottom:8px">Nginx<small>静态资源与反向代理</small></div>
  <div class="cols"><div class="node">Vue 构建产物<small>静态文件</small></div><div class="node">Django + DRF<small>Gunicorn / Uvicorn</small></div></div></div>
<div class="link"><span>Django ORM（仅内网）</span><i></i></div>
<div class="layer"><div class="lname">数据库服务器<small>本项目独立</small></div><div class="nodes" style="grid-template-columns:1fr">
  <div class="node cy">MySQL 8.0<small>独立数据库、独立账号，账号仅授权本库</small></div></div></div>'''

PAGE = '''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{title}</title>
<style>{css}</style></head>
<body><div id="d" style="width:{width}px">{body}</div></body></html>
'''
MERMAID_PAGE = '''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{title}</title>
<style>html,body{{margin:0;padding:0;background:#fff}}#d{{display:inline-block;padding:16px}}</style></head>
<body><div id="d"><pre class="mermaid">
{code}
</pre></div>
<script src="{lib}"></script>
<script>{config}</script></body></html>
'''


def page_html(did, kind, lib_rel):
    """返回某张图的完整 HTML"""
    if kind == 'html':
        body = {'architecture': ARCH_HTML, 'deployment': DEPLOY_HTML, 'func_structure': func_html()}[did]
        return PAGE.format(title=did, css=BASE_CSS, width=900, body=body)
    return MERMAID_PAGE.format(title=did, code=html.escape(CODE[did]).strip(), lib=lib_rel, config=CONFIG)


def write_all(out_dir, lib_rel, png_dir):
    """写出每张图的 HTML，并返回 agent-browser batch 命令（截图先写入 png_dir，核对无误后再覆盖正式文件）"""
    out_dir = os.path.abspath(out_dir)          # 相对路径拼出的 file:// 地址打不开，必须转成绝对路径
    os.makedirs(out_dir, exist_ok=True)
    cmds = []
    for did, _caption, kind in DIAGRAMS:
        with open(os.path.join(out_dir, f'{did}.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(page_html(did, kind, lib_rel))
        cmds.append(['open', 'file:///' + os.path.join(out_dir, f'{did}.html').replace(os.sep, '/')])
        if kind != 'html':          # Mermaid 是异步渲染，等 SVG 出现再截图
            cmds.append(['wait', '--fn', '!!document.querySelector("#d svg")'])
        cmds.append(['screenshot', '--full', f'{png_dir}/{did}.png'])
    return cmds


HERE = os.path.dirname(os.path.abspath(__file__))
PNG_DIR = os.path.join(HERE, 'figures', 'diagrams')      # 设计图 PNG 的存放处，产品方案从这里取图

if __name__ == '__main__':
    out_dir, lib_rel = sys.argv[1], sys.argv[2]           # HTML 输出目录（临时目录）、mermaid.min.js 相对它的路径
    png_dir = PNG_DIR.replace(os.sep, '/')
    os.makedirs(png_dir, exist_ok=True)
    commands = write_all(out_dir, lib_rel, png_dir)
    if len(sys.argv) > 3:
        with open(sys.argv[3], 'w', encoding='utf-8') as f:
            json.dump(commands, f)
    sys.stdout.reconfigure(encoding='utf-8')
    print(f'{len(DIAGRAMS)} 张图的 HTML -> {out_dir}')
    print(f'截图命令 {len(commands)} 条；PNG 输出到 {png_dir}')
