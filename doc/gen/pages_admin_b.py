# -*- coding: utf-8 -*-
"""管理员页（二）：赛程编排 / 成绩管理 / 用户管理 / 公告管理"""
from common import (ADMIN, JUDGE, MEET, RUN, UNITS,
                    btn, card, field, filters, ico, inp, link, page_head, person, sel, table, tag, ta)


def admin_schedule():
    head = page_head('赛程编排', '对审核通过的报名按项目、组别编排比赛时间与场地，并指定录入裁判',
                     btn('导出赛程', 'ghost', icon='download'))
    filt = filters([('赛事', sel([MEET], 0)), ('日期', sel(['全部', '11-15 周日', '11-14 周六']))], btn('查询', 'primary', 'sm', 'search'))
    queue = (('男子 1500 米 · 决赛', '已通过 48 人', True), ('女子 1500 米 · 决赛', '已通过 39 人', False),
             ('男子 200 米 · 决赛', '预赛晋级 8 人', False), ('女子 200 米 · 决赛', '预赛晋级 8 人', False),
             ('男子三级跳远 · 决赛', '已通过 28 人', False), ('女子跳高 · 决赛', '已通过 31 人', False))
    q = ''.join(f'<a class="{"on" if on else ""}"><span>{ico("timer", "ico ico-sm")} {n}</span><span class="small muted">{c}</span></a>'
                for n, c, on in queue)
    left = card('待编排项目', f'<div class="queue">{q}</div>', '11 月 15 日 · 剩 6 组', cls='board-queue', raw=True)
    form = ''.join([
        field('项目', sel(['男子 1500 米', '女子 1500 米', '男子 200 米']), req=True), field('组别', sel(['男子组', '女子组']), req=True),
        field('轮次', sel(['决赛', '预赛']), req=True), field('赛程编号', inp('KC-0115-024（自动生成）')),
        field('比赛日期', inp('2026-11-15', type='date'), req=True), field('开始时间', inp('09:00', type='time'), req=True),
        field('场地', inp('径赛跑道'), req=True), field('录入裁判', sel(['刘建国', '陈志强', '周敏']), req=True),
    ])
    right = card('编排 · 男子 1500 米 · 男子组 · 决赛', f'<div class="form-grid">{form}</div>'
                 f'<div class="between mt16"><span class="small muted">审核通过 48 人</span>'
                 f'<span class="row">{btn("取消")}{btn("保存并编排下一项", "primary", icon="check")}</span></div>',
                 '保存后进入已编排赛程，发布后各角色可在线查询')
    done = table(['赛程编号', '日期', '时间', '项目', '组别', '轮次', '场地', '录入裁判', '状态', '操作'], [
        ['KC-0114-001', '11-14', '08:30', '男子 100 米', '男子组', '预赛', '径赛跑道', JUDGE, tag('已发布', 'good'), op()],
        ['KC-0114-005', '11-14', '09:10', '女子 100 米', '女子组', '预赛', '径赛跑道', JUDGE, tag('已发布', 'good'), op()],
        ['KC-0114-009', '11-14', '10:20', '男子 400 米', '男子组', '预赛', '径赛跑道', JUDGE, tag('已发布', 'good'), op()],
        ['KC-0114-018', '11-14', '15:50', '男子 800 米', '男子组', '预赛 第 1 组', '径赛跑道', JUDGE, tag('已发布', 'good'), op()],
        ['KC-0114-023', '11-15', '08:30', '女子 800 米', '女子组', '决赛', '径赛跑道', JUDGE, tag('待发布', 'warn'), op()],
        ['KC-0114-024', '11-15', '09:40', '男子 100 米', '男子组', '决赛', '径赛跑道', JUDGE, tag('待发布', 'warn'), op()],
    ])
    return head + filt + f'<div class="board">{left}{right}</div><div class="mt16">{card("已编排赛程", done, "共 38 场 · 已发布 32 场 · 待发布 6 场", "", raw=True)}</div>'


def op(edit=True):
    return '', f'<span class="ops">{btn("编辑", "link", "sm") if edit else ""}{btn("删除", "link danger", "sm")}</span>'


def race(name, grp):
    """项目与「组别 · 轮次」合成两行一格，减少表格列数"""
    return f'<span class="strong">{name}</span><br><span class="small muted">{grp}</span>'


def admin_results():
    head = page_head('成绩管理', '确认发布裁判提交的成绩，导出成绩数据', btn('导出全部成绩', 'ghost', icon='download'))
    filt = filters([('赛事', sel([MEET], 0)), ('项目', sel(['全部项目', '男子 100 米', '男子 800 米', '男子跳高'])),
                    ('状态', sel(['全部', '待发布', '已发布', '录入中']))], btn('查询', 'primary', 'sm', 'search'))
    data = [  # 编号, 时间, 项目, 组别轮次, 裁判, 提交, 已录, 人数, 状态, 类别
        ('KC-0114-003', '11-14 09:00', '男子跳高', '男子组 · 决赛', '陈志强', '11-14 11:20', 18, 18, '待发布', 'warn'),
        ('KC-0114-014', '11-14 10:50', '女子 400 米', '女子组 · 预赛 第 3 组', JUDGE, '11-14 11:35', 8, 8, '待发布', 'warn'),
        ('KC-0114-015', '11-14 11:00', '女子 400 米', '女子组 · 预赛 第 4 组', JUDGE, '11-14 11:48', 9, 9, '待发布', 'warn'),
        ('KC-0114-018', '11-14 15:50', '男子 800 米', '男子组 · 预赛 第 1 组', JUDGE, '—', 8, 10, '录入中', 'brand'),
        ('KC-0114-019', '11-14 16:00', '男子 800 米', '男子组 · 预赛 第 2 组', JUDGE, '—', 0, 9, '录入中', 'brand'),
        ('KC-0114-001', '11-14 08:30', '男子 100 米', '男子组 · 预赛（4 组）', JUDGE, '11-14 10:02', 32, 32, '已发布', 'good'),
        ('KC-0114-005', '11-14 09:10', '女子 100 米', '女子组 · 预赛（4 组）', JUDGE, '11-14 10:40', 29, 29, '已发布', 'good'),
        ('KC-0114-009', '11-14 10:20', '男子 400 米', '男子组 · 预赛（3 组）', JUDGE, '11-14 12:05', 26, 26, '已发布', 'good'),
    ]
    rows = []
    for no, t, item, grp, judge, sub, done, n, st, kind in data:
        if st == '待发布':
            act = ('', f'<span class="ops">{btn("预览", "link", "sm", "eye")}{btn("发布", "primary", "sm", "check")}</span>')
        elif st == '已发布':
            act = ('', f'<span class="ops">{btn("查看", "link", "sm", "eye")}{btn("导出", "ghost", "sm", "download")}{btn("撤回", "link danger", "sm")}</span>')
        else:
            act = ('', btn('查看进度', 'link', 'sm'))
        rows.append([no, t, race(item, grp), judge, ('num', sub), ('num', f'{done} / {n}'), tag(st, kind), act])
    tbl = table(['赛程编号', '比赛时间', '比赛', '录入裁判', '提交时间', '已录 / 人数', '状态', '操作'], rows, num=(1, 4))
    alert = (f'<div class="alert mb12">{ico("medal", "ico ico-sm")}<span>发布后运动员与观众即可查询；已发布成绩如需更正，先撤回再由裁判重新录入。</span></div>')
    return head + filt + alert + card('成绩列表', tbl + '<div class="count">共 41 场 · 待发布 3 场</div>', '', '', raw=True)


def admin_users():
    head = page_head('用户管理', '维护账号并分配角色，不同角色登录后呈现不同功能菜单',
                     btn('新增用户', 'primary', icon='plus'))
    filt = filters([('角色', sel(['全部', '管理员', '裁判', '运动员'])), ('状态', sel(['全部', '启用', '禁用'])),
                    ('关键词', inp('', '姓名 / 学号 / 手机号'))], btn('查询', 'primary', 'sm', 'search'))
    data = [  # 账号, 姓名, 单位, 角色, 类别, 手机, 状态
        ('admin', ADMIN, '教务处', '管理员', 'brand', '139****0001', '启用'),
        ('0215001', JUDGE, '体育学院', '裁判', 'warn', '138****2261', '启用'),
        ('0215002', '陈志强', '体育学院', '裁判', 'warn', '137****0873', '启用'),
        ('2023010215', '李明浩', UNITS[0], '运动员', 'muted', '136****4310', '启用'),
        ('2024010118', '张一鸣', UNITS[1], '运动员', 'muted', '135****7782', '启用'),
        ('2023010109', '赵俊杰', UNITS[4], '运动员', 'muted', '138****9905', '禁用'),
        ('2024020231', '周子墨', UNITS[5], '运动员', 'muted', '139****1120', '启用'),
    ]
    rows = []
    for acc, nm, unit, role, kind, phone, st in data:
        on = st == '启用'
        rows.append([acc, person(nm, unit), tag(role, kind), phone, tag(st, 'good' if on else 'crit'),
                     ('', f'<span class="ops">{btn("编辑", "link", "sm")}{btn("禁用" if on else "启用", "link danger" if on else "link", "sm")}</span>')])
    tbl = table(['账号', '姓名 / 单位', '角色', '手机号', '状态', '操作'], rows)
    roles = ''.join(
        f'<div class="card col-4"><div class="card-body"><div class="row mb8">{ico(i)}<b>{r}</b></div>'
        f'<p class="small muted">{desc}</p></div></div>' for i, r, desc in (
            ('shield', '管理员', '赛事与项目管理、报名审核、赛程编排、成绩发布、用户与公告管理'),
            ('timer', '裁判', '查看执裁赛程，录入并提交比赛成绩'),
            ('user', '运动员', '注册登录、在线报名、查询个人赛程与成绩、查看公告')))
    return head + filt + f'<div class="grid mb16">{roles}</div>' + card('用户列表', tbl + '<div class="count">共 1,286 个账号</div>', '', '', raw=True)


def admin_notices():
    head = page_head('公告管理', '发布赛事通知、赛程变更等公告', btn('发布公告', 'primary', icon='send'))
    items = (('关于运动会部分项目比赛时间调整的通知', '11-13', '置顶', 'brand'), ('冬季长跑赛报名截止提醒', '11-12', '已发布', 'good'),
             ('运动会期间场地开放与安全须知', '11-10', '已发布', 'good'), ('"新生杯"乒乓球赛成绩公示', '11-09', '已发布', 'good'),
             ('11 月 15 日决赛赛程安排', '草稿', '草稿', 'muted'))
    lst = ''.join(f'<li><a class="{"on" if n == 0 else ""}"><span>{t}</span>'
                  f'<span class="small muted">{d}</span></a>{tag(st, k)}</li>' for n, (t, d, st, k) in enumerate(items))
    left = card('公告列表', f'<ul class="list">{lst}</ul>', '共 12 条 · 置顶 1 条', '', raw=True)
    form = ''.join([
        field('公告标题', inp(items[0][0]), req=True), field('关联赛事', sel([MEET, RUN, '不关联'])),
        f'<div class="field"><label>发布方式</label><label class="check"><input type="checkbox" checked>置顶显示</label></div>',
        f'<div class="field" style="grid-column:1/-1">{field("公告内容", ta("各学院、各位裁判、各位运动员：\n\n因上午径赛项目比赛延时，原定 13:30 开始的男子 800 米预赛调整至 15:50 开始，比赛场地不变。请各参赛单位及时通知运动员。\n\n特此通知。\n\n校体育运动委员会\n2026 年 11 月 13 日", "请输入公告内容", 'input editor'))}</div>',
    ])
    right = card('编辑公告', f'<div class="form-grid">{form}</div><div class="between mt16"><span class="small muted">最后修改：2026-11-13 17:20 · {ADMIN}</span>'
                  f'<span class="row">{btn("删除", "danger", icon="x")}{btn("保存", "primary", icon="check")}</span></div>')
    return head + f'<div class="grid"><div class="col-4">{left}</div><div class="col-8">{right}</div></div>'


PAGES = {
    'admin_schedule': dict(title='赛程编排', group='管理员', shell='console', theme='console', render=admin_schedule),
    'admin_results': dict(title='成绩管理', group='管理员', shell='console', theme='console', render=admin_results),
    'admin_users': dict(title='用户管理', group='管理员', shell='console', theme='console', render=admin_users),
    'admin_notices': dict(title='公告管理', group='管理员', shell='console', theme='console', render=admin_notices),
}
