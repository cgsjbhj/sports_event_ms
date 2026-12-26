# -*- coding: utf-8 -*-
"""前台公共页与运动员页：登录 / 注册 / 门户首页 / 赛事中心 / 在线报名"""
from common import (ATHLETE, MEET, RUN, SPRING, TT, UNITS,
                    btn, card, field, ico, inp, kv, link, page_head, sel, table, tag)

_BRAND_SUB = '运动员 · 观众端'


def go(text, page):
    """表格里的单个文字链接"""
    return '', link(text, page, 'link', 'sm', 'arrow')


def _brand_panel(title, text):
    """登录、注册页左侧的橙色品牌区"""
    brand = (f'<a class="brand" href="portal_home.html"><span class="brand-mark">{ico("trophy")}</span>'
             f'<span class="brand-text"><b>体育赛事管理系统</b><small>Sports Event Management System</small></span></a>')
    feat = ''.join(f'<div>{ico("check", "ico ico-sm")} {t}</div>' for t in ('在线报名与审核', '赛程编排与查询', '成绩自动排名', '公告及时通知'))
    return f'''<section class="login-brand">{brand}
  <h1>{title}</h1><p>{text}</p><div class="login-feat">{feat}</div>
</section>'''


def login():
    demo = ''.join(link(t, p, 'ghost', 'sm') for t, p in
                   (('运动员端', 'portal_home'), ('裁判端', 'judge_console'), ('管理端', 'admin_home')))
    form = ''.join([
        field('用户名 / 学号', inp('2023010215'), req=True),
        field('密码', inp('', '请输入密码', 'password'), req=True),
    ])
    return f'''<div class="login">
{_brand_panel('赛事报名、赛程编排、成绩发布，一站式在线完成', '面向校园与群众性体育赛事，为管理员、裁判、运动员提供统一的线上工作平台，替代表格与纸质登记。')}
<section class="login-panel"><div class="login-card">
  <h2>欢迎回来</h2><p class="sub small mb8">登录后按角色进入对应工作台</p>
  <div class="tabs"><a class="on">登录</a><a href="register.html">注册</a></div>
  <div class="form-grid" style="grid-template-columns:1fr">{form}</div>
  <div class="mt16">{link('登　录', 'portal_home', 'primary')}</div>
  <p class="small muted mt12">还没有账号？<a href="register.html">注册运动员账号</a></p>
  <div class="mt16"><div class="small muted mb8">原型演示入口</div><div class="demo-roles">{demo}</div></div>
</div></section>
</div>'''


def register():
    form = ''.join([
        field('用户名', inp('', '4–20 位字母、数字或下划线'), req=True),
        field('密码', inp('', '至少 8 位，包含字母和数字', 'password'), req=True),
        field('确认密码', inp('', '再次输入密码', 'password'), req=True),
        field('姓名', inp(ATHLETE), req=True), field('学号', inp('2023010215'), req=True),
        field('学院 / 单位', sel(UNITS, 0), req=True), field('联系电话', inp('138 0123 6789'), req=True),
    ])
    return f'''<div class="login">
{_brand_panel('注册运动员账号，在线完成赛事报名', '注册后即可选择赛事与项目提交报名申请，并查询个人赛程与成绩。裁判与管理员账号由管理员统一创建。')}
<section class="login-panel"><div class="login-card">
  <h2>创建账号</h2><p class="sub small mb8">运动员注册</p>
  <div class="tabs"><a href="login.html">登录</a><a class="on">注册</a></div>
  <div class="form-grid" style="grid-template-columns:1fr">{form}</div>
  <div class="mt16">{link('注　册', 'login', 'primary')}</div>
  <p class="small muted mt12">已有账号？<a href="login.html">去登录</a></p>
</div></section>
</div>'''


def portal_home():
    hero = f'''<section class="hero"><div class="hero-main">
  <h1>{MEET}</h1>
  <p>比赛时间 2026-11-14 至 11-15 · 校田径场 · 主办：校体育运动委员会</p>
  <div class="hero-chips"><span>报名 1,286 人次</span><span>18 个项目</span><span>12 个参赛单位</span><span>第一天 · 进行中</span></div>
</div>
<div class="hero-cta">{link('查看赛程', 'my_schedule', 'invert', icon='calendar')}{link('成绩查询', 'results_query', 'dark', icon='medal')}</div>
</section>'''
    schedule = table(['时间', '项目', '组别', '轮次', '场地', '状态'], [
        ['08:30', '男子 100 米', '男子组', '预赛', '径赛跑道', tag('已结束', 'muted')],
        ['09:10', '女子 100 米', '女子组', '预赛', '径赛跑道', tag('已结束', 'muted')],
        ['10:20', '男子 400 米', '男子组', '预赛', '径赛跑道', tag('已结束', 'muted')],
        ['14:00', '男子跳远', '男子组', '决赛', '田赛区', tag('进行中', 'brand')],
        ['15:50', '男子 800 米', '男子组', '预赛', '径赛跑道', tag('已结束', 'muted')],
        ['16:10', '男子 200 米', '男子组', '预赛', '径赛跑道', tag('进行中', 'brand')],
        ['16:40', '女子 800 米', '女子组', '预赛', '径赛跑道', tag('未开始', 'muted')],
    ])
    notices = '<ul class="list">' + ''.join(
        f'<li><a>{t}</a><span class="small muted">{d}</span></li>' for t, d in (
            ('关于运动会部分项目比赛时间调整的通知', '11-13'), ('冬季长跑赛报名截止提醒：12 月 5 日', '11-12'),
            ('运动会期间场地开放与安全须知', '11-10'), ('"新生杯"乒乓球赛成绩公示', '11-09'))) + '</ul>'
    quick = ''.join(link(f'{ico(i, "ico")}<b>{t}</b><span class="small muted">{s}</span>', p, cls='ev')
                    for i, t, s, p in (('trophy', '赛事中心', '浏览赛事与项目', 'events'),
                                       ('clipboard', '在线报名', '选项目 · 提交审核', 'registration'),
                                       ('calendar', '我的赛程', '个人参赛日程', 'my_schedule'),
                                       ('medal', '成绩查询', '排名与个人成绩', 'results_query')))
    upcoming = ''.join(
        f'<article class="ev"><div class="ev-top">{ico(i)}</div><h3>{name}</h3>'
        f'<div class="ev-meta"><span>{when}</span><span>{scale}</span></div>'
        f'<div class="between">{tag(st, kind)}{cta}</div></article>'
        for name, when, scale, st, kind, cta, i in (
            (RUN, '2026-12-12 · 环校道路', '2 个项目 · 报名 156 人', '报名中', 'brand', link('去报名', 'registration', 'primary', 'sm'), 'flag'),
            (SPRING, '2027-04 · 校田径场', '项目待发布', '未开始', 'muted', btn('查看', 'ghost', 'sm'), 'trophy')))
    return hero + f'''<div class="grid">
  <div class="col-8">{card('赛程速览', schedule, f'11 月 14 日 · 共 23 场', link('完整赛程', 'my_schedule', 'ghost', 'sm'), raw=True)}</div>
  <div class="col-4">{card('赛事公告', notices, '管理员发布 · 最新 4 条', '', raw=True)}</div>
</div>
<h3 class="section-title">快速入口</h3>
<div class="quick-grid">{quick}</div>
<h3 class="section-title">即将开赛</h3>
<div class="ev-grid">{upcoming}</div>'''


def events():
    head = page_head('赛事中心', '浏览已发布的赛事，查看比赛项目与竞赛规则', '')
    items = ((MEET, '11-14 至 11-15 · 校田径场', '进行中', 'brand', True), (RUN, '12-12 · 环校道路', '报名中', 'brand', False),
             (TT, '11-07 至 11-08 · 体育馆乒乓球区', '已结束', 'muted', False), (SPRING, '2027-04 · 校田径场', '未开始', 'muted', False))
    lst = ''.join(f'<li><a href="events.html" class="{"on" if on else ""}"><span class="strong">{n}</span>'
                  f'<br><span class="small muted">{w}</span></a>{tag(s, k)}</li>' for n, w, s, k, on in items)
    info = kv([('比赛时间', '2026-11-14 至 2026-11-15'), ('比赛地点', '校田径场'), ('主办单位', '校体育运动委员会'),
               ('报名截止', '2026-11-10 24:00'), ('赛事状态', tag('进行中', 'brand')),
               ('赛事简介', '面向全校学生的年度田径运动会，设 18 个比赛项目，以学院为单位组织参赛。')])
    proj = table(['项目名称', '组别', '赛制', '排名规则', '限报 / 已报', '操作'], [
        ['男子 100 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '100 / 96'), go('报名', 'registration')],
        ['女子 100 米', '女子组', '预赛 + 决赛', '用时短者名次前', ('num', '100 / 72'), go('报名', 'registration')],
        ['男子 200 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '100 / 61'), go('报名', 'registration')],
        ['男子 800 米', '男子组', '预赛 + 决赛', '用时短者名次前', ('num', '60 / 58'), go('报名', 'registration')],
        ['男子跳远', '男子组', '决赛', '成绩远者名次前', ('num', '60 / 44'), go('报名', 'registration')],
        ['男子铅球', '男子组', '决赛', '成绩远者名次前', ('num', '40 / 40'), '<span class="small muted">已满</span>'],
    ])
    detail = card(MEET, info + f'<h4 class="section-title">比赛项目</h4>' + proj,
                  '已显示 6 个项目，共 18 个', link('在线报名', 'registration', 'primary', 'sm', 'clipboard'))
    return head + f'<div class="grid"><div class="col-4">{card("赛事列表", f"<ul class=\"list\">{lst}</ul>", "", "", raw=True)}</div><div class="col-8">{detail}</div></div>'


def registration():
    steps = ''.join(f'<li class="{c}"><i>{n}</i>{t}</li>' for n, t, c in
                    ((1, '选择赛事', 'done'), (2, '选择项目', 'on'), (3, '填写信息', ''), (4, '提交审核', '')))
    picks = ''.join(
        f'<label><span><span class="strong">{n}</span> <span class="small muted">{g} · {rule} · 限报 {cap} 人 · 已报 {cur}</span></span>'
        f'<input type="checkbox"{" checked" if on else ""}{" disabled" if full else ""}></label>'
        for n, g, rule, cap, cur, on, full in (
            ('男子 100 米', '男子组 · 预赛 + 决赛', '用时短者名次前', 100, 96, True, False),
            ('男子 200 米', '男子组 · 预赛 + 决赛', '用时短者名次前', 100, 61, True, False),
            ('男子 400 米', '男子组 · 预赛 + 决赛', '用时短者名次前', 100, 74, False, False),
            ('男子 800 米', '男子组 · 预赛 + 决赛', '用时短者名次前', 60, 58, False, False),
            ('男子跳远', '男子组 · 决赛', '成绩远者名次前', 60, 44, False, False),
            ('男子铅球', '男子组 · 决赛', '成绩远者名次前', 40, 40, False, True)))
    pick_card = card('选择项目', f'<div class="pick mt12">{picks}</div>',
                     f'{MEET} · 每人限报 2 个单项，项目满员后不可再报')
    form = ''.join([field('姓名', inp(ATHLETE), req=True), field('学号', inp('2023010215'), req=True),
                    field('学院 / 单位', sel(UNITS, 0), req=True), field('联系电话', inp('138 0123 6789'), req=True)])
    form_card = card('报名信息', f'<div class="form-grid">{form}</div>',
                     '与学籍信息保持一致，便于资格审查与成绩登记', cls='mt16')
    summary = f'''<div class="summary">
<div><span class="muted">赛事</span><b>{MEET}</b></div>
<div><span class="muted">已选项目</span><b>男子 100 米、男子 200 米</b></div>
<div><span class="muted">代表单位</span><b>{UNITS[0]}</b></div></div>
<div class="alert mt16">{ico("megaphone", "ico ico-sm")}<span>提交后由管理员审核，审核结果在"我的报名"中查看；审核通过后编入赛程。</span></div>
<div class="mt16">{link("提交报名", "registration", "primary", icon="send")}</div>'''
    mine = table(['报名编号', '赛事', '项目', '提交时间', '状态', '审核意见'], [
        ['BM20261103021', MEET, '男子 100 米', '2026-11-03 10:12', tag('已通过', 'good'), '通过，已编入赛程'],
        ['BM20261103021', MEET, '男子 200 米', '2026-11-03 10:12', tag('已通过', 'good'), '通过，已编入赛程'],
        ['BM20261103022', MEET, '男子跳远', '2026-11-03 10:30', tag('已驳回', 'crit'), '超出每人限报 2 个单项'],
        ['BM20261028007', TT, '男子单打', '2026-10-28 19:40', tag('已通过', 'good'), '通过'],
        ['BM20261112015', RUN, '男子组 5 公里', '2026-11-12 16:05', tag('待审核', 'warn'), '—'],
    ])
    return (f'<ol class="steps">{steps}</ol><div class="grid"><div class="col-8">{pick_card}{form_card}</div>'
            f'<div class="col-4"><aside class="sticky-aside">{card("报名确认", summary)}</aside></div></div>'
            f'<div class="mt16">{card("我的报名记录", mine, "", "", raw=True)}</div>')


PAGES = {
    'login': dict(title='登录', group='公共', shell='login', theme='portal', render=login),
    'register': dict(title='注册', group='公共', shell='login', theme='portal', render=register),
    'portal_home': dict(title='首页', group='运动员', shell='portal', theme='portal', render=portal_home),
    'events': dict(title='赛事中心', group='运动员', shell='portal', theme='portal', render=events),
    'registration': dict(title='在线报名', group='运动员', shell='portal', theme='portal', render=registration),
}
