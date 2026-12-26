# -*- coding: utf-8 -*-
"""管理员页（一）：首页 / 赛事管理 / 报名审核"""
from common import (MEET, RUN, SPRING, TODAY, TT, UNITS,
                    btn, card, field, filters, inp, link, page_head, person, sel, stat, table, tag, ta)


def admin_home():
    head = page_head('首页', f'{TODAY} · {MEET}第一个比赛日', '')
    kp = (stat('赛事', '4 场', '进行中 1 · 报名中 1') + stat('注册用户', '1,286', '运动员 1,283 人')
          + stat('今日赛程', '23 场', '已结束 15 场') + stat('已发布成绩', '9 项', '待发布 3 场'))
    todo = '<ul class="list">' + ''.join(
        f'<li>{link(t, p, cls="row")}<span class="row">{tag(n, k)}{link("去处理", p, "link", "sm")}</span></li>' for t, p, n, k in (
            ('报名审核', 'admin_registrations', '23 条', 'warn'), ('赛程编排', 'admin_schedule', '6 组', 'warn'),
            ('成绩发布', 'admin_results', '3 场', 'warn'), ('用户管理', 'admin_users', '裁判 2 人', 'muted'))) + '</ul>'
    notices = '<ul class="list">' + ''.join(
        f'<li><a href="admin_notices.html">{t}</a><span class="small muted">{d}</span></li>' for t, d in (
            ('关于运动会部分项目比赛时间调整的通知', '11-13 · 置顶'), ('冬季长跑赛报名截止提醒', '11-12'),
            ('运动会期间场地开放与安全须知', '11-10'), ('"新生杯"乒乓球赛成绩公示', '11-09'))) + '</ul>'
    return (head + f'<div class="kpi-row">{kp}</div><div class="grid">'
            f'<div class="col-7">{card("待办事项", todo, "需要处理的业务", "", raw=True)}</div>'
            f'<div class="col-5">{card("最新公告", notices, "", link("公告管理", "admin_notices", "link", "sm"), raw=True)}</div></div>')


def admin_events():
    head = page_head('赛事管理', '维护赛事基本信息与比赛项目', btn('新建赛事', 'primary', icon='plus'))
    ev_rows = [[('num', '<input type="checkbox" checked>' if on else ''), name, when, tag(st, kind)]
               for name, when, st, kind, on in ((MEET, '11-14 至 11-15', '进行中', 'brand', True), (RUN, '12-12', '报名中', 'brand', False),
                                                (TT, '11-07 至 11-08', '已结束', 'muted', False), (SPRING, '2027-04', '未开始', 'muted', False))]
    ev_table = table(['', '赛事名称', '时间', '状态'], ev_rows, hl=0)
    form = ''.join([
        field('赛事名称', inp(MEET), req=True),
        field('开始日期', inp('2026-11-14', type='date'), req=True), field('结束日期', inp('2026-11-15', type='date'), req=True),
        field('比赛地点', inp('校田径场'), req=True), field('主办单位', inp('校体育运动委员会')),
        field('报名截止', inp('2026-11-10', type='date')),
        field('赛事状态', sel(['进行中', '报名中', '未开始', '已结束'])),
        f'<div class="field" style="grid-column:1/-1">{field("赛事简介", ta("面向全校学生的年度田径运动会，设 18 个比赛项目，以学院为单位组织参赛。"))}</div>',
    ])
    edit = card('新建 / 编辑赛事', f'<div class="form-grid">{form}</div><div class="between mt16">{btn("删除", "danger", icon="x")}'
                f'<span class="row">{btn("重置")}{btn("保存", "primary", icon="check")}</span></div>', cls='mt16')
    items = table(['项目名称', '组别', '赛制', '排名规则', '限报', '已报', '操作'], [
        ['男子 100 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '100'), ('num', '96'), op()],
        ['女子 100 米', '女子组', '预赛 + 决赛', '用时短者名次前', ('num', '100'), ('num', '72'), op()],
        ['男子 200 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '100'), ('num', '61'), op()],
        ['男子 800 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '60'), ('num', '58'), op()],
        ['男子跳远', '男子组', '决赛', '成绩远者名次前', ('num', '60'), ('num', '44'), op()],
        ['男子铅球', '男子组', '决赛', '成绩远者名次前', ('num', '40'), ('num', '40'), op()],
    ], num=(4, 5))
    right = card('比赛项目 · ' + MEET, items, '共 18 个项目 · 已显示 6 个', link('新增项目', 'admin_events', 'primary', 'sm', 'plus'), raw=True)
    return head + f'<div class="grid"><div class="col-5">{card("赛事列表", ev_table, "", "", raw=True)}{edit}</div><div class="col-7">{right}</div></div>'


def op():
    return '', f'<span class="ops">{btn("编辑", "link", "sm")}{btn("删除", "link danger", "sm")}</span>'


def admin_registrations():
    head = page_head('报名审核', '审核通过的运动员方可编入赛程', btn('导出报名表', 'ghost', icon='download'))
    filt = filters([('赛事', sel([MEET, RUN, TT], 0)), ('项目', sel(['全部项目', '男子 100 米', '男子 200 米', '男子铅球'])),
                    ('状态', sel(['待审核', '全部', '已通过', '已驳回'])), ('关键词', inp('', '姓名 / 学号 / 报名编号'))],
                   btn('查询', 'primary', 'sm', 'search'))
    data = [  # 编号, 姓名, 单位下标, 赛事, 项目, 提交时间, 状态, 类别, 意见
        ('BM20261113118', '邓子昂', 1, MEET, '男子 800 米', '11-13 19:22', '待审核', 'warn', '—'),
        ('BM20261113117', '罗一凡', 0, MEET, '男子 100 米', '11-13 18:40', '待审核', 'warn', '—'),
        ('BM20261113116', '许哲瀚', 5, MEET, '男子铅球', '11-13 17:05', '待审核', 'warn', '—'),
        ('BM20261113115', '沈昱辰', 3, MEET, '男子跳远', '11-13 16:48', '待审核', 'warn', '—'),
        ('BM20261113114', '叶欣然', 2, MEET, '女子 800 米', '11-13 15:10', '待审核', 'warn', '—'),
        ('BM20261112096', '程雨薇', 6, MEET, '女子 1500 米', '11-12 20:31', '已通过', 'good', '通过'),
        ('BM20261112095', '方俊杰', 4, MEET, '男子 1500 米', '11-12 19:02', '已通过', 'good', '通过'),
        ('BM20261112093', '卢思琪', 7, MEET, '女子铅球', '11-12 10:15', '已驳回', 'crit', '不符合参赛条件'),
    ]
    rows = []
    for no, nm, u, ev, item, t, st, kind, note in data:
        pending = st == '待审核'
        act = ('', f'<span class="ops">{btn("通过", "primary", "sm", "check")}{btn("驳回", "danger", "sm", "x")}</span>') if pending else ('', btn('查看', 'link', 'sm'))
        rows.append([('num', '<input type="checkbox">' if pending else ''), no, person(nm, UNITS[u]), ev, item, ('num', t), tag(st, kind), note, act])
    tbl = table(['', '报名编号', '姓名 / 单位', '赛事', '项目', '提交时间', '状态', '审核意见', '操作'], rows)
    return head + filt + card('报名列表', tbl + '<div class="count">共 386 条，其中待审核 23 条</div>', '', '', raw=True)


PAGES = {
    'admin_home': dict(title='首页', group='管理员', shell='console', theme='console', render=admin_home),
    'admin_events': dict(title='赛事管理', group='管理员', shell='console', theme='console', render=admin_events),
    'admin_registrations': dict(title='报名审核', group='管理员', shell='console', theme='console', render=admin_registrations),
}
