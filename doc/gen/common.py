# -*- coding: utf-8 -*-
"""页面原型的公共构件：图标、组件片段、演示数据。
页面内容只在这里定义一次；配色由 <html data-style> 选择一套令牌：
console = 后台（管理员、裁判）蓝色为主；portal = 前台（运动员、观众）与登录、注册页橙白。
演示数据的情景日期：2026-11-14（校秋季田径运动会第一个比赛日）。"""
import sys

sys.stdout.reconfigure(encoding='utf-8')

# ---------------------------------------------------------------- 图标（24×24 描边）
ICONS = {
    'home': '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    'trophy': '<path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4"/><path d="M16 6h3a3 3 0 0 1-3 4"/>'
              '<path d="M12 13v4"/><path d="M9 21h6"/><path d="M10 17h4v4h-4z"/>',
    'calendar': '<path d="M4 6h16v14H4z"/><path d="M4 10h16"/><path d="M8 3v4"/><path d="M16 3v4"/>',
    'clipboard': '<path d="M6 4h12v17H6z"/><path d="M9 4h6v3H9z"/><path d="M9 12h6"/><path d="M9 16h4"/>',
    'timer': '<circle cx="12" cy="14" r="7"/><path d="M12 11v3l2.5 2"/><path d="M10 2h4"/><path d="M12 2v3"/>',
    'shield': '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    'megaphone': '<path d="M3 11v3l3 1 11 5V4L6 10z"/><path d="M9 16v4"/>',
    'users': '<circle cx="9" cy="8" r="3.5"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="M16 5a3.5 3.5 0 0 1 0 6"/>'
              '<path d="M17 14a5.5 5.5 0 0 1 4 5.3"/>',
    'search': '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    'plus': '<path d="M12 5v14"/><path d="M5 12h14"/>',
    'download': '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M4 20h16"/>',
    'eye': '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'edit': '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M14 6l4 4"/>',
    'check': '<path d="M5 12l5 5L20 7"/>',
    'x': '<path d="M6 6l12 12"/><path d="M18 6 6 18"/>',
    'logout': '<path d="M10 4H5v16h5"/><path d="M14 8l4 4-4 4"/><path d="M18 12H9"/>',
    'lock': '<path d="M6 11h12v10H6z"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 5h12l-2 4 2 4H5"/>',
    'send': '<path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4z"/>',
    'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    'pin': '<path d="M12 21s7-6 7-11a7 7 0 1 0-14 0c0 5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    'medal': '<circle cx="12" cy="15" r="5"/><path d="M9 3l3 6 3-6"/><path d="M9 3h6"/>',
    'file': '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6"/><path d="M9 16h6"/>',
    'refresh': '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>',
    'arrow': '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
    'play': '<circle cx="12" cy="12" r="9"/><path d="M10 8l6 4-6 4z"/>',
}


def sprite():
    """图标符号表，挂在每页 body 开头"""
    symbols = ''.join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items())
    return f'<svg xmlns="http://www.w3.org/2000/svg" style="position:absolute;width:0;height:0;overflow:hidden" aria-hidden="true">{symbols}</svg>'


def ico(name, cls='ico'):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-{name}"/></svg>'


# ---------------------------------------------------------------- 组件片段
def btn(text, kind='ghost', size='', icon=None):
    """静态原型里的按钮：只呈现外观，不绑定动作"""
    cls = f'btn btn-{kind}' + (f' btn-{size}' if size else '')
    return f'<button type="button" class="{cls}">{ico(icon, "ico ico-sm") if icon else ""}{text}</button>'


def link(text, page, kind='', size='', icon=None, cls=''):
    """跳到同目录下的另一页；kind 为空时是普通文字链接"""
    if kind:
        return f'<a class="btn btn-{kind}{" btn-" + size if size else ""}" href="{page}.html">{ico(icon, "ico ico-sm") if icon else ""}{text}</a>'
    return f'<a class="{cls}" href="{page}.html">{text}</a>'


def tag(text, kind='muted'):
    """状态标签：圆点 + 文字，颜色从不单独承载含义"""
    return f'<span class="tag tag-{kind}"><i class="dot"></i>{text}</span>'


def table(cols, rows, num=(), foot=None, hl=None):
    """cols 表头；rows 二维列表，单元格可为字符串或 (class, html)；num 为右对齐的数字列下标；hl 为高亮行下标"""
    th = ''.join(f'<th class="{"num" if i in num else ""}">{c}</th>' for i, c in enumerate(cols))
    trs = []
    for n, r in enumerate(rows):
        tds = []
        for i, c in enumerate(r):
            k, html = c if isinstance(c, tuple) else ('', c)
            tds.append(f'<td class="{"num" if i in num else k}">{html}</td>')
        trs.append(f'<tr class="{"top" if n == hl else ""}">' + ''.join(tds) + '</tr>')
    foot_html = f'<tfoot><tr>{foot}</tr></tfoot>' if foot else ''
    return (f'<div class="table-wrap"><table class="tbl"><thead><tr>{th}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody>{foot_html}</table></div>')


def ops(*btns):
    """操作列：td 保持普通单元格，按钮放在单元格内的行内容器里"""
    return '', f'<span class="ops">{"".join(btns)}</span>'


def card(title, body, sub='', tools='', cls='', raw=False):
    """raw=True 时 body 不包 card-body（表格直接贴卡片头）"""
    head = ''
    if title:
        sub_html = f'<div class="card-sub">{sub}</div>' if sub else ''
        head = f'<div class="card-head"><div><div class="card-title">{title}</div>{sub_html}</div><div>{tools}</div></div>'
    inner = body if raw else f'<div class="card-body">{body}</div>'
    return f'<section class="card {cls}">{head}{inner}</section>'


def field(label, control, req=False, hint=''):
    hint_html = f'<span class="small muted">{hint}</span>' if hint else ''
    return f'<div class="field"><label class="{"req" if req else ""}">{label}</label>{control}{hint_html}</div>'


def inp(value='', ph='', type='text', cls='input'):
    return f'<input class="{cls}" type="{type}" value="{value}" placeholder="{ph}">'


def sel(opts, i=0, cls='select'):
    return f'<select class="{cls}">' + ''.join(
        f'<option{" selected" if n == i else ""}>{o}</option>' for n, o in enumerate(opts)) + '</select>'


def ta(text='', ph='', cls='input'):
    return f'<textarea class="{cls}" placeholder="{ph}">{text}</textarea>'


def filters(items, actions=''):
    rows = ''.join(f'<div class="filter-item"><label>{lb}</label>{ctl}</div>' for lb, ctl in items)
    return f'<div class="filters">{rows}{f"<div>{actions}</div>" if actions else ""}</div>'


def stat(label, value, note=''):
    """统计卡片：标签 + 数值 + 一行说明（不做趋势图）"""
    n = f'<div class="stat-delta">{note}</div>' if note else ''
    return f'<div class="stat"><div class="stat-label">{label}</div><div class="stat-value">{value}</div>{n}</div>'


def page_head(title, sub='', actions=''):
    return f'<div class="page-head"><div><h1>{title}</h1>{f"<p>{sub}</p>" if sub else ""}</div>' \
           f'<div class="page-actions">{actions}</div></div>'


def avatar(name):
    return f'<span class="avatar">{name[-2:]}</span>'


def person(name, unit=''):
    unit_html = f'<br><span class="small muted">{unit}</span>' if unit else ''
    return f'<span class="row">{avatar(name)}<span><span class="strong">{name}</span>{unit_html}</span></span>'


def kv(items):
    """键值列表：赛事详情、比赛信息等"""
    body = ''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in items)
    return f'<dl class="kv">{body}</dl>'


def tips(items):
    """图标 + 文字的提示列表"""
    body = ''.join(f'<li>{ico(i, "ico ico-sm")} <span>{t}</span></li>' for i, t in items)
    return f'<ul class="list tips">{body}</ul>'


# ---------------------------------------------------------------- 演示数据（均为个人项目的示例数据）
MEET = '2026 年校秋季田径运动会'
RUN = '2026 年校园冬季长跑赛'
TT = '2026 年"新生杯"乒乓球赛'
SPRING = '2027 年校春季田径运动会'
EVENTS = [MEET, RUN, TT]
UNITS = ['信息工程学院', '机械工程学院', '外国语学院', '艺术学院', '体育学院', '经济管理学院', '教育学院', '人文学院']
ADMIN = '王海涛'
JUDGE = '刘建国'
ATHLETE = '李明浩'
TODAY = '2026-11-14 周六'
