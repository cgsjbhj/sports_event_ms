# -*- coding: utf-8 -*-
"""裁判端页（后台）：裁判工作台 / 成绩录入"""
from common import (JUDGE, MEET, TODAY, UNITS,
                    btn, card, ico, inp, kv, link, page_head, person, sel, stat, table, tag)


def judge_console():
    head = page_head('裁判工作台', f'{JUDGE} · 径赛裁判 · {MEET}', '')
    now = (f'<div class="alert">{ico("play", "ico ico-sm")}<span><b>当前进行</b>　男子 200 米 · 男子组 · 预赛 · '
           f'16:10 · 径赛跑道</span></div>')
    kp = (stat('今日执裁', '7 场', '径赛项目') + stat('已录入', '3 场', '成绩已发布')
          + stat('待录入', '2 场', '比赛已结束') + stat('进行中与未开始', '2 场', '最近一场 16:40'))
    rows = [  # 时间, 项目, 组别 · 轮次, 场地, 状态, 状态类别, 是否待录入
        ('08:30', '男子 100 米', '男子组 · 预赛（4 组）', '径赛跑道', '已录入 · 已发布', 'good', False),
        ('09:10', '女子 100 米', '女子组 · 预赛（4 组）', '径赛跑道', '已录入 · 已发布', 'good', False),
        ('10:20', '男子 400 米', '男子组 · 预赛（3 组）', '径赛跑道', '已录入 · 已发布', 'good', False),
        ('15:50', '男子 800 米', '男子组 · 预赛 第 1 组', '径赛跑道', '已结束 · 待录入', 'warn', True),
        ('16:00', '男子 800 米', '男子组 · 预赛 第 2 组', '径赛跑道', '已结束 · 待录入', 'warn', True),
        ('16:10', '男子 200 米', '男子组 · 预赛（4 组）', '径赛跑道', '进行中', 'brand', False),
        ('16:40', '女子 800 米', '女子组 · 预赛（3 组）', '径赛跑道', '未开始', 'muted', False),
    ]
    body = [[t, item, grp, place, tag(st, kind),
             ('', link('录入成绩', 'score_entry', 'primary', 'sm') if pending else btn('查看', 'ghost', 'sm'))]
            for t, item, grp, place, st, kind, pending in rows]
    mine = table(['时间', '项目', '组别 · 轮次', '场地', '状态', '操作'], body, num=(0,))
    return (head + now + f'<div class="kpi-row mt16">{kp}</div>'
            f'{card("我的执裁赛程", mine, TODAY + " · 按比赛时间排序", "", raw=True)}')


def score_entry():
    actions = btn('保存', 'ghost', icon='file') + link('提交成绩', 'score_entry', 'primary', icon='check')
    head = page_head('成绩录入', '男子 800 米 · 男子组 · 预赛 第 1 组 · 2026-11-14 15:50 · 径赛跑道', actions)
    alert = (f'<div class="alert">{ico("timer", "ico ico-sm")}<span>录入后系统按用时自动排名（用时短者名次前）；提交后由管理员确认发布，'
             f'发布后运动员与观众可查询。</span></div>')
    runners = [  # 号码, 姓名, 单位下标, 成绩, 备注
        ('0177', '马天佑', 6, '2:08.35', '正常'), ('0126', '冯子轩', 1, '2:09.12', '正常'),
        ('0193', '蒋昊然', 0, '2:10.47', '正常'), ('0240', '韩宇轩', 5, '2:11.03', '正常'),
        ('0108', '曹志豪', 4, '2:12.66', '正常'), ('0165', '谢明轩', 7, '2:13.90', '正常'),
        ('0219', '唐嘉豪', 3, '2:15.28', '正常'), ('0151', '彭子谦', 2, '2:16.44', '正常'),
        ('0234', '董浩然', 6, '', '正常'), ('0188', '袁一鸣', 1, '', '弃权'),
    ]
    rows = []
    for n, (no, nm, u, t, note) in enumerate(runners, 1):
        done = bool(t)
        rows.append([str(n), no, person(nm, UNITS[u]), inp(t, '分:秒.百分秒', cls='input score-input'),
                     ('num', f'<b>{n if done else "—"}</b>'), sel(['正常', '弃权', '犯规'], ['正常', '弃权', '犯规'].index(note))])
    entry = table(['序号', '号码', '姓名 / 单位', '成绩', '名次', '备注'], rows, num=(0, 1))
    info = kv([('赛程编号', 'KC-0114-018'), ('赛事', MEET), ('项目 / 组别', '男子 800 米 · 男子组'),
               ('轮次', '预赛 第 1 组'), ('比赛时间', '2026-11-14 15:50'), ('场地', '径赛跑道'),
               ('录入裁判', JUDGE), ('报名人数', '10 人'), ('录入进度', '8 / 10')])
    return (head + alert + f'<div class="grid"><div class="col-8">{card("成绩录入表", entry, "共 10 人 · 已录 8 人 · 名次由系统计算", btn("重新排名", "ghost", "sm", "refresh"), raw=True)}</div>'
            f'<div class="col-4">{card("比赛信息", info)}</div></div>')


PAGES = {
    'judge_console': dict(title='裁判工作台', group='裁判', shell='console', theme='console', render=judge_console),
    'score_entry': dict(title='成绩录入', group='裁判', shell='console', theme='console', render=score_entry),
}
