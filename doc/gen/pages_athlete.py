# -*- coding: utf-8 -*-
"""运动员前台页：我的赛程 / 成绩查询"""
from common import (ATHLETE, EVENTS, JUDGE, MEET, UNITS,
                    btn, card, filters, inp, kv, link, page_head, person, sel, table, tag)


def my_schedule():
    head = page_head('我的赛程', f'{ATHLETE} · {UNITS[0]} · 号码 0215', '')
    filt = filters([('赛事', sel(EVENTS, 0)), ('状态', sel(['全部', '未开始', '进行中', '已结束']))], btn('查询', 'primary', 'sm', 'search'))

    def day(title, sub, rows):
        items = ''.join(
            f'<li class="{"on" if on else ""}"><time>{t}</time>　<b>{ev}</b><br>'
            f'<span class="small muted">{grp} · {place}</span><br>{st}</li>' for t, ev, grp, place, st, on in rows)
        return card(title, f'<ul class="tl">{items}</ul>', sub)

    d1 = day('11 月 14 日 周六', '第 1 比赛日 · 本人 2 场', [
        ('08:30', '男子 100 米', '男子组 · 预赛 第 4 组 · 6 道', '径赛跑道', tag('已结束', 'muted'), False),
        ('16:10', '男子 200 米', '男子组 · 预赛 第 2 组 · 5 道', '径赛跑道', tag('进行中', 'brand'), True),
    ])
    d2 = day('11 月 15 日 周日', '第 2 比赛日 · 本人 2 场', [
        ('09:40', '男子 100 米', '男子组 · 决赛', '径赛跑道', tag('未开始', 'muted') + ' <span class="small muted">预赛第 2 名晋级</span>', False),
        ('10:30', '男子 200 米', '男子组 · 决赛', '径赛跑道', tag('未开始', 'muted'), False),
    ])
    full = table(['日期', '时间', '项目', '组别', '轮次', '场地', '状态'], [
        ['11-14', '08:30', '男子 100 米', '男子组', '预赛 第 4 组', '径赛跑道', tag('已结束', 'muted')],
        ['11-14', '16:10', '男子 200 米', '男子组', '预赛 第 2 组', '径赛跑道', tag('进行中', 'brand')],
        ['11-15', '09:40', '男子 100 米', '男子组', '决赛', '径赛跑道', tag('未开始', 'muted')],
        ['11-15', '10:30', '男子 200 米', '男子组', '决赛', '径赛跑道', tag('未开始', 'muted')],
    ], num=(0, 1))
    return (head + filt + f'<div class="grid"><div class="col-6">{d1}</div><div class="col-6">{d2}</div></div>'
            f'<div class="mt16">{card("全部赛程", full, "当前赛事中本人参加的全部比赛", "", raw=True)}</div>')


def results_query():
    head = page_head('成绩查询', '成绩经裁判录入、管理员确认发布后对外公示', '')
    filt = filters([('赛事', sel(EVENTS, 0)), ('项目', sel(['男子 100 米', '女子 100 米', '男子 400 米', '男子跳高'])),
                    ('组别', sel(['男子组', '女子组'])), ('轮次', sel(['预赛', '决赛']))], btn('查询', 'primary', 'sm', 'search'))
    mine = ''.join(f'<div class="stat"><div class="stat-label">{lb}</div><div class="stat-value">{v}</div>'
                   f'<div class="stat-delta">{d}</div></div>' for lb, v, d in (
                       ('我的名次', '第 2 名', '男子 100 米 · 预赛'), ('我的成绩', '11.41 s', '预赛 第 4 组 · 6 道')))
    rows = [  # 名次, 号码, 姓名, 单位下标, 组别 · 道次, 成绩
        (1, '0102', '王思远', 4, '第 1 组 · 4 道', '11.28'), (2, '0215', ATHLETE, 0, '第 4 组 · 6 道', '11.41'),
        (3, '0118', '张一鸣', 1, '第 2 组 · 5 道', '11.45'), (4, '0109', '赵俊杰', 4, '第 3 组 · 3 道', '11.52'),
        (5, '0231', '周子墨', 5, '第 1 组 · 7 道', '11.61'), (6, '0144', '郑凯文', 2, '第 4 组 · 2 道', '11.70'),
        (7, '0226', '黄子健', 3, '第 2 组 · 8 道', '11.78'), (8, '0153', '徐嘉豪', 7, '第 3 组 · 1 道', '11.85'),
        (9, '0171', '孙天宇', 6, '第 1 组 · 2 道', '11.92'), (10, '0207', '何俊熙', 1, '第 2 组 · 1 道', '12.01'),
    ]
    ranking = table(['名次', '号码', '姓名 / 单位', '组别 · 道次', '成绩', '状态'],
                    [[str(rk), no, person(nm, UNITS[u]), lane, ('num', f'{t} s'), tag('已发布', 'good')] for rk, no, nm, u, lane, t in rows],
                    num=(0, 1), hl=1)
    info = kv([('赛事', MEET), ('项目', '男子 100 米 · 男子组'), ('轮次', '预赛（4 组，共 32 人）'),
               ('比赛时间', '2026-11-14 08:30'), ('录入裁判', JUDGE), ('发布时间', '2026-11-14 10:05')])
    other = '<ul class="list">' + ''.join(
        f'<li><span><span class="strong">{item}</span><br><span class="small muted">{rnd} · {t}</span></span>{st}</li>' for item, rnd, t, st in (
            ('男子 100 米', '决赛', '11-15 09:40', tag('未开始', 'muted')),
            ('男子 200 米', '预赛', '11-14 16:10', tag('录入中', 'warn')),
            ('男子 200 米', '决赛', '11-15 10:30', tag('未开始', 'muted')))) + '</ul>'
    return (head + filt + f'<div class="grid"><div class="col-4"><div class="kpi-row" style="grid-template-columns:repeat(2,1fr)">{mine}</div>'
            f'{card("比赛信息", info)}{card("我的其他项目", other, "", "", raw=True, cls="mt16")}</div>'
            f'<div class="col-8">{card("男子 100 米 · 男子组 · 预赛 · 成绩与名次", ranking, "按用时升序排名 · 取前 8 名晋级决赛", link("查看决赛名单", "results_query", "link", "sm"), raw=True)}</div></div>')


PAGES = {
    'my_schedule': dict(title='我的赛程', group='运动员', shell='portal', theme='portal', render=my_schedule),
    'results_query': dict(title='成绩查询', group='运动员', shell='portal', theme='portal', render=results_query),
}
