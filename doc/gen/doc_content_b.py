# -*- coding: utf-8 -*-
"""产品方案内容（二）：数据库设计、类设计、接口设计。块类型与占位符约定见 doc_content_a.py。"""

# ---------------------------------------------------------------- 数据表：键 -> (中文名, 表名, 字段说明)
# 字段：(字段名, 类型, 可空, 键, 说明)
DB_TABLES = {
    'role': ('角色表', 'role', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('code', 'VARCHAR(20)', '否', 'UK', '角色编码：admin、judge、athlete'),
        ('name', 'VARCHAR(20)', '否', '', '角色名称：管理员、裁判、运动员'),
    ]),
    'user': ('用户表', 'user', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('username', 'VARCHAR(50)', '否', 'UK', '登录名'),
        ('password', 'VARCHAR(128)', '否', '', '密码的哈希值，由 Django 生成，不保存明文'),
        ('role_id', 'BIGINT', '否', 'FK', '角色，关联 role.id'),
        ('real_name', 'VARCHAR(50)', '否', '', '姓名'),
        ('student_no', 'VARCHAR(20)', '是', '', '学号，运动员必填'),
        ('unit', 'VARCHAR(100)', '是', '', '学院或单位'),
        ('phone', 'VARCHAR(20)', '是', '', '联系电话'),
        ('status', 'TINYINT', '否', '', '状态：1 启用，0 禁用'),
        ('created_at', 'DATETIME', '否', '', '创建时间'),
    ]),
    'event': ('赛事表', 'event', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('name', 'VARCHAR(100)', '否', '', '赛事名称'),
        ('start_date', 'DATE', '否', '', '开始日期'),
        ('end_date', 'DATE', '否', '', '结束日期'),
        ('venue', 'VARCHAR(100)', '是', '', '比赛地点'),
        ('organizer', 'VARCHAR(100)', '是', '', '主办单位'),
        ('reg_deadline', 'DATETIME', '是', '', '报名截止时间'),
        ('status', 'VARCHAR(20)', '否', '', '状态：未开始、报名中、进行中、已结束'),
        ('description', 'TEXT', '是', '', '赛事简介'),
        ('created_by', 'BIGINT', '是', 'FK', '创建人，关联 user.id'),
        ('created_at', 'DATETIME', '否', '', '创建时间'),
    ]),
    'event_item': ('比赛项目表', 'event_item', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('event_id', 'BIGINT', '否', 'FK', '所属赛事，关联 event.id'),
        ('name', 'VARCHAR(50)', '否', '', '项目名称'),
        ('group_name', 'VARCHAR(20)', '否', '', '组别'),
        ('format', 'VARCHAR(50)', '是', '', '赛制，如「预赛 + 决赛」「决赛」'),
        ('rank_rule', 'VARCHAR(10)', '否', '', '排名规则：asc 用时短者在前，desc 成绩大者在前'),
        ('unit', 'VARCHAR(10)', '否', '', '成绩单位：秒、米、次'),
        ('max_entries', 'INT', '否', '', '限报人数'),
        ('rule', 'TEXT', '是', '', '竞赛规则'),
    ]),
    'registration': ('报名表', 'registration', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('reg_no', 'VARCHAR(30)', '否', 'UK', '报名编号'),
        ('item_id', 'BIGINT', '否', 'FK', '报名的比赛项目，关联 event_item.id'),
        ('user_id', 'BIGINT', '否', 'FK', '报名人，关联 user.id'),
        ('unit', 'VARCHAR(100)', '是', '', '报名时填写的单位'),
        ('status', 'VARCHAR(20)', '否', '', '状态：待审核、已通过、已驳回'),
        ('review_remark', 'VARCHAR(200)', '是', '', '审核意见'),
        ('reviewer_id', 'BIGINT', '是', 'FK', '审核人，关联 user.id'),
        ('reviewed_at', 'DATETIME', '是', '', '审核时间'),
        ('submitted_at', 'DATETIME', '否', '', '提交时间'),
    ]),
    'schedule': ('赛程表', 'schedule', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('schedule_no', 'VARCHAR(30)', '否', 'UK', '赛程编号'),
        ('item_id', 'BIGINT', '否', 'FK', '比赛项目，关联 event_item.id'),
        ('round', 'VARCHAR(20)', '否', '', '轮次：预赛、决赛'),
        ('heat_no', 'INT', '否', '', '第几组；不分组的比赛记 0'),
        ('start_time', 'DATETIME', '否', '', '开始时间'),
        ('venue', 'VARCHAR(100)', '否', '', '场地'),
        ('judge_id', 'BIGINT', '是', 'FK', '录入裁判，关联 user.id'),
        ('status', 'VARCHAR(20)', '否', '', '比赛状态：未开始、进行中、已结束'),
        ('published', 'TINYINT', '否', '', '赛程是否发布：0 否，1 是'),
        ('result_status', 'VARCHAR(20)', '否', '', '成绩状态：未录入、录入中、待发布、已发布、已撤回'),
        ('created_at', 'DATETIME', '否', '', '创建时间'),
    ]),
    'result': ('成绩表', 'result', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('schedule_id', 'BIGINT', '否', 'FK', '所属赛程，关联 schedule.id'),
        ('registration_id', 'BIGINT', '否', 'FK', '对应的报名，关联 registration.id'),
        ('score', 'DECIMAL(10,3)', '是', '', '成绩：径赛以秒为单位，田赛以米为单位；弃权、犯规时为空'),
        ('rank', 'INT', '是', '', '名次，由系统计算'),
        ('points', 'INT', '否', '', '得分，由系统计算，默认 0'),
        ('remark', 'VARCHAR(20)', '否', '', '备注：正常、弃权、犯规'),
        ('entered_at', 'DATETIME', '是', '', '录入时间'),
    ]),
    'notice': ('公告表', 'notice', [
        ('id', 'BIGINT', '否', 'PK', '自增主键'),
        ('event_id', 'BIGINT', '是', 'FK', '关联赛事，关联 event.id；不关联任何赛事时为空'),
        ('title', 'VARCHAR(100)', '否', '', '标题'),
        ('content', 'TEXT', '否', '', '内容'),
        ('is_top', 'TINYINT', '否', '', '是否置顶：0 否，1 是'),
        ('status', 'VARCHAR(20)', '否', '', '状态：草稿、已发布'),
        ('published_at', 'DATETIME', '是', '', '发布时间'),
        ('created_by', 'BIGINT', '否', 'FK', '发布人，关联 user.id'),
        ('created_at', 'DATETIME', '否', '', '创建时间'),
    ]),
}
DB_ORDER = ['role', 'user', 'event', 'event_item', 'registration', 'schedule', 'result', 'notice']

RELATIONS = [
    ['角色 — 用户', '1 : N', 'user.role_id', '一个角色对应多个用户，每个用户只有一个角色'],
    ['赛事 — 比赛项目', '1 : N', 'event_item.event_id', '一个赛事包含多个比赛项目'],
    ['用户 — 报名', '1 : N', 'registration.user_id', '一个运动员有多条报名记录'],
    ['比赛项目 — 报名', '1 : N', 'registration.item_id', '运动员与比赛项目通过报名表形成多对多关系'],
    ['比赛项目 — 赛程', '1 : N', 'schedule.item_id', '一个项目可编排为多场赛程（如预赛若干组、决赛）'],
    ['用户 — 赛程', '1 : N', 'schedule.judge_id', '一名裁判执裁多场赛程；每场赛程指定一名录入裁判'],
    ['赛程 — 成绩', '1 : N', 'result.schedule_id', '一场赛程产生多条成绩'],
    ['报名 — 成绩', '1 : 0..1', 'result.registration_id', '一条报名在一场赛程中最多对应一条成绩'],
    ['赛事 — 公告', '1 : N', 'notice.event_id', '一条公告可关联一个赛事，也可不关联'],
]

STATUS_VALUES = [
    ['赛事', 'event.status', '未开始、报名中、进行中、已结束'],
    ['报名', 'registration.status', '待审核、已通过、已驳回'],
    ['赛程', 'schedule.status', '未开始、进行中、已结束'],
    ['赛程', 'schedule.published', '0 未发布、1 已发布'],
    ['成绩', 'schedule.result_status', '未录入、录入中、待发布、已发布、已撤回'],
    ['成绩记录', 'result.remark', '正常、弃权、犯规'],
    ['公告', 'notice.status', '草稿、已发布'],
]

RANK_CODE = '''POINTS = [9, 7, 6, 5, 4, 3, 2, 1]          # 前 8 名的得分

def rank(self, schedule):
    """按项目的排名规则计算一场赛程的名次与得分（ResultService 的方法）"""
    rows = list(Result.objects.filter(schedule=schedule))
    valid = [r for r in rows if r.remark == "正常" and r.score is not None]
    valid.sort(key=lambda r: r.score, reverse=(schedule.item.rank_rule == "desc"))
    for i, r in enumerate(valid, start=1):
        r.rank = i
        r.points = POINTS[i - 1] if i <= len(POINTS) else 0
    for r in rows:
        if r not in valid:
            r.rank, r.points = None, 0
    with transaction.atomic():
        Result.objects.bulk_update(rows, ["score", "rank", "points", "remark"])
        schedule.result_status = "待发布"      # 裁判提交后等待管理员确认
        schedule.save(update_fields=["result_status"])'''

SERVICE_CLASSES = [
    ['RegistrationService', '运动员报名', '报名提交时执行规则 R-01 至 R-05 的校验并保存报名记录；管理员审核', 'submit(user_id, item_ids)、review(reg_id, approved, remark)'],
    ['ScheduleService', '赛程编排与发布', '为项目与组别创建赛程，检查场地与裁判的时间冲突（规则 R-06）；发布赛程', 'arrange(item_id, data)、publish(schedule_id)'],
    ['ResultService', '成绩录入、排名、发布', '保存裁判提交的成绩；计算名次与得分（规则 R-07、R-08）；发布与撤回成绩（规则 R-09）',
     'enter(schedule_id, rows)、rank(schedule_id)、publish(schedule_id)、revoke(schedule_id)'],
    ['ExportService', '数据导出', '把报名、赛程、成绩数据写成 Excel 文件', 'results(event_id)、registrations(event_id)、schedules(event_id)'],
    ['RolePermission', '权限控制', '按当前用户的角色判断能否访问接口；后台接口统一挂载', 'has_permission(request, view)'],
]

FRONT_CLASSES = [
    ['router', '路由表与权限守卫', '每条路由声明允许访问的角色；进入页面前检查登录态与角色'],
    ['authStore', '状态管理', '保存 Token、角色与当前用户信息；提供登录、退出和角色判断'],
    ['api', '接口模块', '按后端模块封装接口调用：auth、event、registration、schedule、result、user、notice'],
    ['httpClient', '请求封装', 'Axios 实例；发请求前附加 Token，收到 401 时清除登录态并跳转登录页'],
    ['门户页面、控制台页面', '页面组件', '只负责展示与收集输入，业务判断以服务端返回为准'],
]

# ---------------------------------------------------------------- 接口清单：(模块, 方法, 路径, 说明, 权限)
API_LIST = [
    ('认证与用户', 'POST', '/api/v1/auth/register', '运动员注册', '公开'),
    ('认证与用户', 'POST', '/api/v1/auth/login', '登录，返回 Token 与角色', '公开'),
    ('认证与用户', 'POST', '/api/v1/auth/logout', '退出登录', '已登录'),
    ('认证与用户', 'GET', '/api/v1/auth/me', '当前用户信息', '已登录'),
    ('认证与用户', 'GET', '/api/v1/users', '用户列表，可按角色、状态、关键字筛选', '管理员'),
    ('认证与用户', 'POST', '/api/v1/users', '新增用户', '管理员'),
    ('认证与用户', 'PUT', '/api/v1/users/{id}', '修改用户，含角色分配', '管理员'),
    ('认证与用户', 'PATCH', '/api/v1/users/{id}/status', '启用或禁用用户', '管理员'),
    ('认证与用户', 'DELETE', '/api/v1/users/{id}', '删除用户', '管理员'),
    ('赛事与项目', 'GET', '/api/v1/events', '赛事列表，可按状态筛选', '公开'),
    ('赛事与项目', 'GET', '/api/v1/events/{id}', '赛事详情，含比赛项目', '公开'),
    ('赛事与项目', 'POST', '/api/v1/events', '发布赛事', '管理员'),
    ('赛事与项目', 'PUT', '/api/v1/events/{id}', '修改赛事', '管理员'),
    ('赛事与项目', 'DELETE', '/api/v1/events/{id}', '删除赛事（已有报名时不允许）', '管理员'),
    ('赛事与项目', 'POST', '/api/v1/events/{id}/items', '新增比赛项目', '管理员'),
    ('赛事与项目', 'PUT', '/api/v1/items/{id}', '修改比赛项目', '管理员'),
    ('赛事与项目', 'DELETE', '/api/v1/items/{id}', '删除比赛项目（已有报名时不允许）', '管理员'),
    ('运动员报名', 'POST', '/api/v1/registrations', '提交报名', '运动员'),
    ('运动员报名', 'GET', '/api/v1/registrations/my', '我的报名', '运动员'),
    ('运动员报名', 'GET', '/api/v1/registrations', '报名列表，可按赛事、项目、状态筛选', '管理员'),
    ('运动员报名', 'PATCH', '/api/v1/registrations/{id}/review', '审核：通过或驳回，驳回须填写意见', '管理员'),
    ('赛程', 'GET', '/api/v1/schedules', '已发布的赛程，可按赛事、日期、项目筛选', '公开'),
    ('赛程', 'GET', '/api/v1/schedules/my', '我的赛程', '运动员'),
    ('赛程', 'GET', '/api/v1/schedules/judge', '我的执裁赛程', '裁判'),
    ('赛程', 'POST', '/api/v1/schedules', '编排赛程，保存前检查时间冲突', '管理员'),
    ('赛程', 'PUT', '/api/v1/schedules/{id}', '修改赛程', '管理员'),
    ('赛程', 'PATCH', '/api/v1/schedules/{id}/publish', '发布赛程', '管理员'),
    ('赛程', 'DELETE', '/api/v1/schedules/{id}', '删除赛程（已录入成绩时不允许）', '管理员'),
    ('成绩', 'GET', '/api/v1/schedules/{id}/results', '一场赛程的录入表：参赛名单与已录成绩', '该场裁判、管理员'),
    ('成绩', 'POST', '/api/v1/schedules/{id}/results', '提交本场成绩，服务端自动排名', '该场裁判'),
    ('成绩', 'GET', '/api/v1/results', '已发布的成绩，可按赛事、项目、组别筛选', '公开'),
    ('成绩', 'GET', '/api/v1/results/my', '我的成绩', '运动员'),
    ('成绩', 'PATCH', '/api/v1/schedules/{id}/results/publish', '发布成绩', '管理员'),
    ('成绩', 'PATCH', '/api/v1/schedules/{id}/results/revoke', '撤回成绩', '管理员'),
    ('公告', 'GET', '/api/v1/notices', '已发布的公告，置顶的在前', '公开'),
    ('公告', 'GET', '/api/v1/notices/{id}', '公告详情', '公开'),
    ('公告', 'POST', '/api/v1/notices', '发布公告', '管理员'),
    ('公告', 'PUT', '/api/v1/notices/{id}', '修改公告', '管理员'),
    ('公告', 'DELETE', '/api/v1/notices/{id}', '删除公告', '管理员'),
    ('数据导出', 'GET', '/api/v1/exports/registrations', '导出报名表', '管理员'),
    ('数据导出', 'GET', '/api/v1/exports/schedules', '导出赛程表', '管理员'),
    ('数据导出', 'GET', '/api/v1/exports/results', '导出成绩表', '管理员'),
]

ERROR_CODES = [
    ['0', '成功', '请求处理成功'],
    ['400', '参数错误', '必填项缺失或格式不正确，message 中给出具体字段'],
    ['401', '未登录或登录失效', 'Token 缺失或过期，前端清除登录态并跳转登录页'],
    ['403', '无权限', '已登录但角色不允许访问该接口或该条数据'],
    ['404', '不存在', '访问的对象不存在，或对象未发布而当前用户无权查看'],
    ['409', '业务冲突', '违反业务规则，例如项目已满员、重复报名、超出限报项数、赛程时间冲突'],
    ['500', '服务器错误', '未预期的错误'],
]

EX_REG_REQUEST = '''POST /api/v1/registrations
{"item_ids": [1012, 1014]}'''
EX_REG_RESPONSE_OK = '''{"code": 0, "message": "成功",
 "data": {"reg_nos": ["BM20261103021", "BM20261103022"]}}'''
EX_REG_RESPONSE_409 = '''{"code": 409, "message": "报名失败", "data": {"item_id": 1014, "reason": "项目已满员"}}'''
EX_RESULT_REQUEST = '''POST /api/v1/schedules/2018/results
{"results": [
  {"registration_id": 3301, "score": 128.35, "remark": "正常"},
  {"registration_id": 3302, "score": 129.12, "remark": "正常"},
  {"registration_id": 3310, "score": null,    "remark": "弃权"}
]}'''
EX_RESULT_RESPONSE = '''{"code": 0, "message": "成功",
 "data": {"schedule_id": 2018, "result_status": "待发布",
          "results": [{"registration_id": 3301, "score": 128.35, "rank": 1, "points": 9},
                      {"registration_id": 3302, "score": 129.12, "rank": 2, "points": 7},
                      {"registration_id": 3310, "score": null,    "rank": null, "points": 0}]}}'''
EX_QUERY = '''GET /api/v1/results?event_id=1&item_id=1012&round=预赛

{"code": 0, "message": "成功",
 "data": {"count": 32, "next": null, "previous": null,
          "results": [{"rank": 1, "bib": "0102", "name": "王思远", "unit": "体育学院", "score": "11.28"},
                      {"rank": 2, "bib": "0215", "name": "李明浩", "unit": "信息工程学院", "score": "11.41"}]}}'''

BLOCKS = [
    ('h1', '4 数据库设计'),
    # 引言控制在两行以内：E-R 图高 20cm，要和章标题、引言排在同一页
    ('p', '数据库采用 MySQL 8.0，开发、测试和部署都使用 MySQL，不使用 SQLite。数据表共 {{n:tables}} 张。'
          '实体关系见{{fig:er}}，图中只列出各实体的主键、外键和关键字段。'),
    ('figure', 'er', '实体关系图（E-R）', {'h': 20.0}),
    ('h2', '4.1 实体联系'),
    ('p', '实体之间的联系见{{tab:relations}}。开题报告要求正确处理「运动员与项目之间多对多的报名关系」，'
          '在本设计中由报名表承担：报名表的外键 user_id 和 item_id 把用户与比赛项目连接起来。'),
    ('table', 'relations', '实体联系', ['联系', '类型', '外键', '说明'], RELATIONS, [3.6, 1.7, 3.7, 6.8], 9),
    ('h2', '4.2 数据表结构'),
    ('p', '各表的字段定义如下。「键」一栏中 PK 表示主键，FK 表示外键，UK 表示唯一约束。下文使用逻辑表名，'
          '物理表名由 Django 按应用名自动加前缀，如 sports_user。'),
] + [
    block for key in DB_ORDER for block in (
        ('h3', f'4.2.{DB_ORDER.index(key) + 1} {DB_TABLES[key][0]}（{DB_TABLES[key][1]}）'),
        ('table', f'db_{key}', f'{DB_TABLES[key][0]}（{DB_TABLES[key][1]}）',
         ['字段', '类型', '可空', '键', '说明'],
         [[f[0], f[1], f[2], f[3], f[4]] for f in DB_TABLES[key][2]], [3.6, 3.0, 1.1, 1.1, 7.0], 9),
    )
] + [
    ('h2', '4.3 状态取值'),
    ('p', '流程中的状态统一取下表的值，前后端使用同一组编码。'),
    ('table', 'status_values', '状态取值', ['对象', '字段', '取值'], STATUS_VALUES, [2.4, 5.4, 8.0]),
    ('h2', '4.4 约束与索引'),
    ('bullets', [
        '存储引擎与字符集：InnoDB，utf8mb4。',
        '唯一约束：user.username、role.code、registration.reg_no、schedule.schedule_no，以及成绩表上的（schedule_id, registration_id）组合，'
        '用来保证同一场赛程中一条报名只有一条成绩。',
        '「同一运动员在同一项目下只有一条报名记录」（规则 R-04）不设数据库唯一约束，改由报名提交时的业务逻辑校验，'
        '因为被驳回的报名需要允许重新提交。',
        '外键：各表的外键均带引用完整性约束。删除操作一律先由业务逻辑检查是否存在关联数据（如赛事下有报名时不允许删除），不使用级联删除。',
        '索引：registration（item_id, status）用于按项目统计报名人数与判断是否满员；registration（user_id）用于「我的报名」；'
        'schedule（item_id, start_time）与 schedule（judge_id, start_time）用于赛程查询与时间冲突检查；'
        'result（schedule_id）用于按赛程取成绩；notice（status, is_top, published_at）用于公告排序。',
        '成绩值用 DECIMAL 保存：径赛换算为秒，田赛换算为米。这样排名时可以直接按数值排序（规则 R-07），显示时再按项目的成绩单位格式化。',
        '时间字段统一使用 DATETIME；主键统一使用自增的 BIGINT。',
    ]),

    ('h1', '5 类设计'),
    ('p', '类设计分三部分：数据模型类对应第 4 章的数据表；业务逻辑类与接口类负责处理请求；前端类负责页面、路由与请求。'),
    ('h2', '5.1 数据模型类'),
    ('p', '数据模型类由 Django ORM 实现，每个类对应第 4 章的一张数据表。为便于阅读，类图分两张给出：{{fig:class_model_user}} 是用户、角色、赛事、'
          '比赛项目与公告五个类，{{fig:class_model_entry}} 是报名、赛程与成绩三个类。类中列出的是主键、外键、关键属性和自定义方法。'),
    ('figure', 'class_model_user', '用户与赛事数据模型类图', {'h': 16.5}),
    ('figure', 'class_model_entry', '报名、赛程与成绩数据模型类图', {'w': 15.8}),
    ('p', '两个自定义方法的用途：User.has_role(code) 判断用户是否具有指定角色，供权限类调用；EventItem.is_full() 判断项目是否已满员，供报名校验调用。'),
    ('h2', '5.2 业务逻辑类与接口类'),
    ('p', '业务规则集中在业务逻辑类中，接口类只做参数校验和调用。各业务类的职责见{{tab:services}}；'
          '接口类、业务逻辑类与数据模型类之间的关系见{{fig:class_service}}，图中「数据模型」方框是 5.1 节中模型类的简化表示。'
          '赛事、用户、公告三个模块的接口类只做常规的增删改查，结构与图中类似，为简洁起见图中省略。'),
    ('table', 'services', '业务逻辑类职责', ['类', '所属模块', '职责', '主要方法'], SERVICE_CLASSES, [3.4, 2.6, 6.0, 3.8], 9),
    ('figure', 'class_service', '业务逻辑与接口类图', {'h': 20.0}),
    ('h2', '5.3 前端类'),
    ('p', '前端的结构见{{fig:class_frontend}}。页面组件只负责展示与收集输入；登录态与角色集中在状态管理中；所有接口调用经过同一个请求封装。'),
    ('figure', 'class_frontend', '前端类图', {'h': 19.0}),
    ('table', 'front_classes', '前端类职责', ['类', '角色', '职责'], FRONT_CLASSES, [3.4, 3.0, 9.4], 9),
    ('h2', '5.4 关键实现：自动排名'),
    ('p', '自动排名是开题报告列出的难点之一。ResultService.rank() 的实现如下：先取出该场赛程的全部成绩，只对「备注为正常且成绩非空」的记录排序，'
          '再在一个事务内写回名次、得分与赛程的成绩状态。'),
    ('code', RANK_CODE),

    ('h1', '6 接口设计'),
    ('p', '前后端之间通过 RESTful 风格的接口交换 JSON 数据，接口由 Django REST framework 提供，共 {{n:api}} 个。'),
    ('h2', '6.1 约定'),
    ('bullets', [
        '基础路径：/api/v1。下文路径均省略该前缀。',
        '认证：登录后获得的 Token 放在请求头 Authorization: Bearer <Token> 中。',
        '统一响应：{"code": 错误码, "message": "提示信息", "data": {...}}，前端先判断 code，再取 data。',
        '分页：列表接口支持 page 与 page_size 两个参数，data 中返回 count、next、previous、results。',
        '业务校验：违反业务规则时返回 409，并在 data 中给出违反的规则与原因，前端直接展示。',
    ]),
    ('p', '错误码见{{tab:errors}}。'),
    ('table', 'errors', '错误码', ['code', '含义', '说明'], ERROR_CODES, [1.6, 3.4, 10.8]),
    ('h2', '6.2 接口清单'),
    ('p', '接口按模块列出，权限一栏说明哪些角色可以调用。「公开」表示不需要登录，但只能访问已发布的数据（规则 R-10）。'),
    ('table', 'api', '接口清单', ['模块', '方法', '路径', '说明', '权限'], [list(a) for a in API_LIST], [2.0, 1.3, 6.2, 4.3, 2.0], 8.5),
    ('h2', '6.3 关键接口示例'),
    ('p', '（1）提交报名。一次可提交一个或多个项目；任何一项校验不通过，整次提交都不保存。'),
    ('code', EX_REG_REQUEST),
    ('code', EX_REG_RESPONSE_OK),
    ('code', EX_REG_RESPONSE_409),
    ('p', '（2）提交成绩。成绩以「秒」或「米」为单位传数值，弃权、犯规的记录成绩传空。服务端保存后自动排名，并把赛程的成绩状态置为待发布。'),
    ('code', EX_RESULT_REQUEST),
    ('code', EX_RESULT_RESPONSE),
    ('p', '（3）成绩查询。返回已发布的成绩，按名次升序。成绩按项目的单位格式化为字符串后返回。'),
    ('code', EX_QUERY),
]
