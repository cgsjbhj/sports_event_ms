# -*- coding: utf-8 -*-
"""生成页面原型的静态 HTML（仅用标准库）。

用法（在项目根目录执行）：python doc/gen/build.py
输出：
  doc/page-mockups/<页面>.html    全部页面，同一目录内可互相跳转
  doc/page-mockups/index.html     页面导航
  doc/page-mockups/assets/        样式
页面内容在 pages_*.py 中只定义一次；配色由每页的 theme 决定：
  console（后台：管理员、裁判，蓝色为主）、portal（前台：运动员、观众，及登录注册页，橙白）。"""
import html
import os
import sys

sys.dont_write_bytecode = True      # 不在源码目录留 __pycache__
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import common  # noqa: E402
import pages_admin_a, pages_admin_b, pages_athlete, pages_judge, pages_public  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), 'page-mockups')   # 产物目录：doc/page-mockups/

PAGE_ORDER = [
    'login', 'register',
    'portal_home', 'events', 'registration', 'my_schedule', 'results_query',
    'judge_console', 'score_entry',
    'admin_home', 'admin_events', 'admin_registrations',
    'admin_schedule', 'admin_results', 'admin_users', 'admin_notices',
]
ALL_PAGES = {**pages_public.PAGES, **pages_athlete.PAGES, **pages_judge.PAGES,
             **pages_admin_a.PAGES, **pages_admin_b.PAGES}
GROUPS = [('公共', 'portal'), ('运动员', 'portal'), ('裁判', 'console'), ('管理员', 'console')]
PAGE_DESC = {
    'login': '账号密码登录，按角色进入对应工作台', 'register': '运动员自助注册',
    'portal_home': '赛事公告、今日赛程、快捷入口', 'events': '赛事列表、赛事详情与比赛项目',
    'registration': '选择赛事与项目、填写信息、提交审核', 'my_schedule': '个人参赛日程与比赛状态',
    'results_query': '项目成绩排名与个人成绩',
    'judge_console': '执裁赛程与待录入成绩', 'score_entry': '按赛程录入成绩，系统自动排名',
    'admin_home': '数量概览与待办事项', 'admin_events': '赛事基本信息与比赛项目维护',
    'admin_registrations': '逐条审核报名（通过 / 驳回）', 'admin_schedule': '为项目组别编排时间、场地与裁判',
    'admin_results': '确认发布、撤回与导出成绩', 'admin_users': '账号维护与角色分配',
    'admin_notices': '撰写、发布与置顶公告',
}

PORTAL_MENU = [('portal_home', '首页'), ('events', '赛事中心'), ('registration', '在线报名'),
               ('my_schedule', '我的赛程'), ('results_query', '成绩查询')]
CONSOLE_MENU = {
    'admin': [('概览', [('admin_home', '首页', 'home')]),
              ('赛事运营', [('admin_events', '赛事管理', 'trophy'), ('admin_registrations', '报名审核', 'clipboard'),
                        ('admin_schedule', '赛程编排', 'calendar'), ('admin_results', '成绩管理', 'timer')]),
              ('系统', [('admin_users', '用户管理', 'shield'), ('admin_notices', '公告管理', 'megaphone')])],
    'judge': [('执裁', [('judge_console', '裁判工作台', 'home'), ('score_entry', '成绩录入', 'timer')]),
              ('其他', [('portal_home', '前台首页', 'megaphone')])],
}
ROLE_INFO = {'admin': ('管理端', common.ADMIN), 'judge': ('裁判端', common.JUDGE),
             'athlete': ('运动员端', common.ATHLETE)}
GROUP_ROLE = {'管理员': 'admin', '裁判': 'judge', '运动员': 'athlete', '公共': 'athlete'}   # 页面所属分组 → 角色


def brand(sub, home):
    return (f'<a class="brand" href="{home}.html"><span class="brand-mark">{common.ico("trophy")}</span>'
            f'<span class="brand-text"><b>体育赛事管理系统</b><small>{sub}</small></span></a>')


def user(name, role_text):
    return (f'{common.avatar(name)}<span class="who"><b>{name}</b><small>{role_text}</small></span>'
            f'<a class="icon-btn" href="login.html" title="退出登录">{common.ico("logout")}</a>')


def console_shell(page_id, meta):
    role = GROUP_ROLE[meta['group']]
    label, name = ROLE_INFO[role]
    menu = ''
    for group, items in CONSOLE_MENU[role]:
        menu += f'<div class="menu-group">{group}</div>'
        menu += ''.join(
            f'<a class="menu-item {"on" if pid == page_id else ""}" href="{pid}.html">{common.ico(i)}<span>{t}</span></a>'
            for pid, t, i in items)
    return (f'<div class="app app-console"><aside class="side">{brand(label, "admin_home" if role == "admin" else "judge_console")}'
            f'<nav class="menu">{menu}</nav><div class="side-foot">{user(name, label)}</div></aside>'
            f'<div class="main"><header class="topbar"><div class="crumb">{label} / <b>{meta["title"]}</b></div></header>'
            f'<main class="content">{meta["render"]()}</main></div></div>')


def portal_shell(page_id, meta):
    menu = ''.join(f'<a class="{"on" if pid == page_id else ""}" href="{pid}.html">{t}</a>' for pid, t in PORTAL_MENU)
    return (f'<div class="app app-portal"><header class="pnav">{brand("运动员 · 观众端", "portal_home")}<nav class="pmenu">{menu}</nav>'
            f'<div class="pnav-actions">{user(common.ATHLETE, common.UNITS[0])}</div></header>'
            f'<main class="pcontent">{meta["render"]()}</main>'
            f'<footer class="pfoot">体育赛事管理系统 · 毕业设计页面原型 · 页面内数据均为演示数据</footer></div>')


def document(meta, body):
    return (f'<!doctype html>\n<html lang="zh-CN" data-style="{meta["theme"]}">\n<head>\n'
            f'<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{meta["title"]} · 体育赛事管理系统</title>\n'
            f'<link rel="stylesheet" href="assets/theme.css">\n<link rel="stylesheet" href="assets/shell.css">\n</head>\n'
            f'<body>\n{common.sprite()}\n{body}\n</body>\n</html>\n')


def build_pages():
    for pid in PAGE_ORDER:
        meta = ALL_PAGES[pid]
        body = meta['render']() if meta['shell'] == 'login' else (
            console_shell(pid, meta) if meta['shell'] == 'console' else portal_shell(pid, meta))
        with open(os.path.join(OUT, f'{pid}.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(document(meta, body))
    return len(PAGE_ORDER)


def build_index():
    """页面导航：按角色分组，前台橙、后台蓝"""
    sections = ''
    for gname, theme in GROUPS:
        cards = ''.join(
            f'<a class="card" href="{pid}.html"><b>{html.escape(ALL_PAGES[pid]["title"])}</b>'
            f'<span>{html.escape(PAGE_DESC[pid])}</span></a>' for pid in PAGE_ORDER if ALL_PAGES[pid]['group'] == gname)
        sections += f'<h2 class="{"blue" if theme == "console" else "orange"}"><i></i>{gname}</h2><div class="grid">{cards}</div>'
    page = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>体育赛事管理系统 · 页面原型</title>
<style>
body{{margin:0;font:14px/1.6 "Segoe UI","Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif;color:#1b2333;background:#f2f4f8}}
.wrap{{max-width:1100px;margin:0 auto;padding:36px 24px 56px}}
h1{{font-size:24px;margin:0 0 4px}}.lead{{color:#626b7c;margin:0 0 8px}}
h2{{font-size:16px;margin:28px 0 12px;display:flex;align-items:center;gap:8px}}h2 i{{width:10px;height:10px;border-radius:50%}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
a.card{{display:block;background:#fff;border:1px solid #e2e6ee;border-radius:10px;padding:16px 18px;text-decoration:none;color:inherit}}
a.card:hover{{border-color:#256abf;box-shadow:0 4px 14px rgba(16,38,77,.08)}}
a.card b{{display:block;font-size:15px}}.card span{{color:#626b7c;font-size:12px}}
.note{{margin-top:28px;padding:14px 18px;background:#fff;border:1px solid #e2e6ee;border-radius:10px;color:#4a5568;font-size:13px}}
.orange i{{background:#eb6834}}.blue i{{background:#256abf}}
</style></head><body><div class="wrap">
<h1>体育赛事管理系统 · 页面原型</h1>
<p class="lead">共 {len(PAGE_ORDER)} 个页面 · 页面内数据均为演示数据 · 情景日期 2026-11-14</p>
{sections}
<div class="note">配色：后台（管理员、裁判）以蓝色为主；前台（运动员、观众）以及登录、注册页为橙白。按钮不绑定动作，带链接的菜单和按钮可在页面间跳转。</div>
</div></body></html>
'''
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(page)


if __name__ == '__main__':
    missing = [n for n in ('theme.css', 'shell.css') if not os.path.exists(os.path.join(OUT, 'assets', n))]
    assert not missing, f'缺少样式文件：{missing}'
    n = build_pages()
    build_index()
    print(f'页面 {n} 个，另有 index.html')
    print(f'输出目录：{OUT}')
