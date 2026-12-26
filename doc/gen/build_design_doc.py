# -*- coding: utf-8 -*-
"""生成《体育赛事管理系统 产品方案》的 Word 文档。

用法（在项目根目录执行）：python doc/gen/build_design_doc.py
依赖：python-docx。插图来自 doc/gen/figures/diagrams（设计图）与 doc/gen/figures/pages（页面原型截图），缺图时会报错并说明怎么生成。
正文内容在 doc_content_a/b/c.py 中，按「块」组织；图号、表号按章自动编号，文字里用 {{fig:键}}、{{tab:键}}、{{n:名}} 引用。
生成的文档目录是域代码：用 Word 打开后更新域即得到带页码的目录（项目根 .tmp/rebuild_doc.py 可自动完成并核对页码）。
版面：A4，左右边距 2.6cm，正文宽 15.8cm。"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import doc_content_a as A  # noqa: E402
import doc_content_b as B  # noqa: E402
import doc_content_c as C  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.section import WD_ORIENT, WD_SECTION  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.image.image import Image  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

DOC_DIR = os.path.dirname(HERE)        # doc/：产品方案的输出目录
OUT = os.path.join(DOC_DIR, '产品方案-体育赛事管理系统的设计与实现.docx')
TEXT_W, LAND_W = 15.8, 24.0          # 竖版、横版可用的最大图宽（cm）
MAX_H = 22.0                        # 竖版图的最大高度（cm）
SONG, HEI, LATIN, MONO = '宋体', '黑体', 'Times New Roman', 'Consolas'
HEAD = f'{A.TITLE} · {A.SUBTITLE.split("：")[0]}'

ALL_BLOCKS = A.BLOCKS + B.BLOCKS + C.BLOCKS
COUNTS = {
    'func': len(A.FUNC_POINTS),
    'derived': sum(1 for f in A.FUNC_POINTS if f[5].startswith('由')),
    'tables': len(B.DB_ORDER),
    'api': len(B.API_LIST),
    'pages': len(C.PAGES),
    'portal_pages': len(C.PORTAL_PAGE_IDS),
    'console_pages': len(C.CONSOLE_PAGE_IDS),
}


def number_items():
    """按章给图、表编号，返回 (章数, {'fig': {键: 编号}, 'tab': {键: 编号}})"""
    nums = {'fig': {}, 'tab': {}}
    counter = {'fig': {}, 'tab': {}}
    chapters = set()
    for blk in ALL_BLOCKS:
        if blk[0] == 'h1':
            chapter = int(re.match(r'(\d+)', blk[1]).group(1))
            chapters.add(chapter)
        elif blk[0] in ('figure', 'table'):
            kind = 'fig' if blk[0] == 'figure' else 'tab'
            counter[kind][chapter] = counter[kind].get(chapter, 0) + 1
            nums[kind][blk[1]] = f'{chapter}-{counter[kind][chapter]}'
    return len(chapters), nums


def resolve(text, nums):
    """把 {{fig:键}}、{{tab:键}}、{{n:名}} 换成图号、表号、条数"""
    def repl(m):
        kind, key = m.group(1), m.group(2)
        if kind == 'n':
            return str(COUNTS[key])
        if key not in nums[kind]:
            raise KeyError(f'{kind}:{key} 未编号（占位符出现在被引用的图表之前，或键不存在）')
        return ('图 ' if kind == 'fig' else '表 ') + nums[kind][key]
    out = re.sub(r'\{\{(fig|tab|n):([\w-]+)\}\}', repl, text)
    if '{{' in out:
        raise ValueError(f'未识别的占位符：{out[out.index("{{"):out.index("{{") + 20]}')
    return out


# ---------------------------------------------------------------- 字体与段落
def set_fonts(run_or_style_rpr, cn, latin, size=None, bold=None):
    """同时设置西文与中文字体；去掉会覆盖显式字体的主题字体属性"""
    rpr = run_or_style_rpr
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts')
        rpr.insert(0, rf)
    for attr in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
        rf.attrib.pop(qn(attr), None)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs'):
        rf.set(qn(attr), latin)
    rf.set(qn('w:eastAsia'), cn)


def style_text(style, cn, latin, size, bold=False, color=(0, 0, 0)):
    style.font.name = latin
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(*color)
    rpr = style.element.get_or_add_rPr()
    set_fonts(rpr, cn, latin)
    col = rpr.find(qn('w:color'))
    if col is not None:
        for attr in ('w:themeColor', 'w:themeShade', 'w:themeTint'):
            col.attrib.pop(qn(attr), None)
        col.set(qn('w:val'), '000000')


def run_text(p, text, cn=SONG, latin=LATIN, size=12, bold=False, color=None):
    r = p.add_run(text)
    set_fonts(r._element.get_or_add_rPr(), cn, latin)
    r.font.size = Pt(size)
    r.font.bold = bold
    if color:
        r.font.color.rgb = RGBColor(*color)
    return r


def shade(el_pr, fill):
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill)
    el_pr.append(shd)


# ---------------------------------------------------------------- 文档骨架
def set_margins(sec):
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin = sec.right_margin = Cm(2.6)


def add_field(p, instr, placeholder='1'):
    """插入域代码（目录、页码）：begin、指令、separate、占位文字、end，各包在一个 run 里"""
    def wrap(el):
        p.add_run()._r.append(el)

    def fld(kind):
        el = OxmlElement('w:fldChar')
        el.set(qn('w:fldCharType'), kind)
        wrap(el)

    fld('begin')
    it = OxmlElement('w:instrText')
    it.set(qn('xml:space'), 'preserve')
    it.text = f' {instr} '
    wrap(it)
    fld('separate')
    t = OxmlElement('w:t')
    t.set(qn('xml:space'), 'preserve')
    t.text = placeholder
    wrap(t)
    fld('end')


def setup_document():
    doc = Document()
    # 文档属性：清掉模板自带的 python-docx 字样。Word 保存时会把 Office 用户名写进「最后修改人」，
    # 那一步由 .tmp/scrub_docx.py 在 Word 收尾之后清除；文档要进公开仓库，两处都不能带个人信息。
    props = doc.core_properties
    props.author = ''
    props.last_modified_by = ''
    props.comments = ''
    props.title = '体育赛事管理系统 产品方案：功能需求与技术设计'
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    set_margins(sec)
    normal = doc.styles['Normal']
    style_text(normal, SONG, LATIN, 12)
    normal.paragraph_format.line_spacing = Pt(22)
    normal.paragraph_format.space_after = Pt(0)
    for name, size, before, after in (('Heading 1', 16, 6, 12), ('Heading 2', 14, 12, 6), ('Heading 3', 12, 8, 4)):
        st = doc.styles[name]
        style_text(st, HEI, HEI, size)                  # 黑体本身笔画粗，不再加粗
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.line_spacing = 1.3
        st.paragraph_format.keep_with_next = True
    # 每章从新的一页开始，章末的留白就是有意的分页
    doc.styles['Heading 1'].paragraph_format.page_break_before = True
    # 打开文档时更新域，目录由此生成页码；该元素按 schema 应排在 compat 之前
    upd = OxmlElement('w:updateFields')
    upd.set(qn('w:val'), 'true')
    compat = doc.settings.element.find(qn('w:compat'))
    if compat is not None:
        compat.addprevious(upd)
    else:
        doc.settings.element.append(upd)
    return doc


def add_header_footer(sec):
    sec.different_first_page_header_footer = True      # 封面不显示页眉页脚
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_text(hp, HEAD, SONG, LATIN, 9, color=(0x62, 0x6B, 0x7C))
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_text(fp, '第 ', SONG, LATIN, 9)
    add_field(fp, 'PAGE')
    run_text(fp, ' 页', SONG, LATIN, 9)


def restart_numbering(sec):
    """正文从第 1 页开始编号；pgNumType 按 schema 应排在 cols 之前"""
    pg = OxmlElement('w:pgNumType')
    pg.set(qn('w:start'), '1')
    cols = sec._sectPr.find(qn('w:cols'))
    if cols is not None:
        cols.addprevious(pg)
    else:
        sec._sectPr.append(pg)


def switch_orientation(doc, landscape):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    # 新节会复制上一节的节属性：去掉继承来的「页码从 1 开始」，否则每换一节页码就重新计数
    for old in sec._sectPr.findall(qn('w:pgNumType')):
        sec._sectPr.remove(old)
    sec.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = (Cm(29.7), Cm(21.0)) if landscape else (Cm(21.0), Cm(29.7))
    set_margins(sec)
    sec.different_first_page_header_footer = False   # 新节沿用上一节的页眉页脚，首页也要显示
    return sec


# ---------------------------------------------------------------- 各类块
def add_cover(doc):
    for _ in range(6):
        doc.add_paragraph()
    for text, size in ((A.TITLE, 30), (A.SUBTITLE, 18)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)
        run_text(p, text, HEI, HEI, size, bold=True)
    for _ in range(6):
        doc.add_paragraph()
    for text in ('依据材料：《本科毕业论文(设计)课题任务书》', '《本科毕业论文(设计)开题报告》',
                 '技术栈：Django + Vue + MySQL', '版本：v1.2', '日期：2026 年 12 月'):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(6)
        run_text(p, text, SONG, LATIN, 14)
    sec = switch_orientation(doc, landscape=False)     # 封面后换节，页码从 1 开始
    restart_numbering(sec)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    run_text(p, '目录', HEI, HEI, 16, bold=True)
    toc = doc.add_paragraph()
    add_field(toc, 'TOC \\o "1-2" \\h \\z \\u', '打开文档后如果目录没有自动出现，请在此处右键单击并选择「更新域」。')
    # 此处不再手工分页：一级标题样式已设为「段前分页」，再插分页符会多出一张空白页


def add_para(doc, text, keep_next=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Pt(24)
    if keep_next:
        # 图放不下时会整体移到下一页；说明段与图同页，避免标题和说明被单独留在上一页
        p.paragraph_format.keep_with_next = True
    run_text(p, text)


def add_bullets(doc, items):
    for it in items:
        p = doc.add_paragraph(style='List Bullet')
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.space_after = Pt(2)
        run_text(p, it)


def add_caption(doc, text, before=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6 if before else 3)
    p.paragraph_format.space_after = Pt(3 if before else 10)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = before
    run_text(p, text, SONG, LATIN, 10.5, bold=True)
    return p


def add_table(doc, caption, headers, rows, widths, font_pt):
    add_caption(doc, caption)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    def cell_para(cell, text, bold=False, center=False):
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        # 单元格沿用正文的固定行距会把每行都撑到 22 磅，这里改为单倍行距
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        run_text(p, text, SONG, LATIN, font_pt, bold=bold)

    for i, text in enumerate(headers):
        cell_para(t.rows[0].cells[i], text, bold=True, center=True)
        shade(t.rows[0].cells[i]._tc.get_or_add_tcPr(), 'DCE6F2')
    trpr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader')
    trpr.append(th)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cell_para(cells[i], text)
    for row in t.rows:                       # 逐单元格设宽度，Word 才会按此列宽排版
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    return t


def image_path(key):
    """插图来源：gen/figures/diagrams（设计图）与 gen/figures/pages（页面原型截图）"""
    for folder in ('diagrams', 'pages'):
        path = os.path.join(HERE, 'figures', folder, f'{key}.png')
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f'找不到插图 {key}.png：设计图用 gen/design_diagrams.py 渲染，页面截图用 gen/page_shots.py 生成命令后截图，'
                            f'均输出到 gen/figures/ 下')


def add_figure(doc, key, caption, spec):
    landscape = spec.get('landscape', False)
    if landscape:
        switch_orientation(doc, True)
    path = image_path(key)
    px_w, px_h = Image.from_file(path).px_width, Image.from_file(path).px_height
    ratio = px_h / px_w
    max_w = LAND_W if landscape else TEXT_W
    if 'w' in spec:
        width = min(spec['w'], max_w)
    else:
        width = min(spec['h'] / ratio, max_w)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    # 正文样式是固定行距，Word 会把行内图片裁到行高以内（只露出图片最下面一条），放图的段落必须用单倍行距
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(path, width=Cm(width))
    add_caption(doc, caption, before=False)
    if landscape:
        switch_orientation(doc, False)


def add_code(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = pf.right_indent = Cm(0.3)
    pf.space_before = pf.space_after = Pt(6)
    pf.line_spacing = Pt(14)
    pf.keep_together = True
    ppr = p._p.get_or_add_pPr()
    shade(ppr, 'F2F2F2')
    lines = text.split('\n')
    for n, line in enumerate(lines):
        r = p.add_run(line)
        set_fonts(r._element.get_or_add_rPr(), SONG, MONO)
        r.font.size = Pt(9)
        if n < len(lines) - 1:
            r.add_break()


def build():
    doc = setup_document()
    add_header_footer(doc.sections[0])
    add_cover(doc)
    for n, blk in enumerate(ALL_BLOCKS):
        kind = blk[0]
        next_is_figure = n + 1 < len(ALL_BLOCKS) and ALL_BLOCKS[n + 1][0] == 'figure'
        if kind in ('h1', 'h2', 'h3'):
            level = int(kind[1])
            p = doc.add_paragraph(style=f'Heading {level}')
            run_text(p, resolve(blk[1], NUMS), HEI, HEI, {1: 16, 2: 14, 3: 12}[level])
        elif kind == 'p':
            add_para(doc, resolve(blk[1], NUMS), keep_next=next_is_figure)
        elif kind == 'bullets':
            add_bullets(doc, [resolve(it, NUMS) for it in blk[1]])
        elif kind == 'table':
            _, key, caption, headers, rows, widths = blk[:6]
            font_pt = blk[6] if len(blk) > 6 else 10.5
            add_table(doc, f'表 {NUMS["tab"][key]} {resolve(caption, NUMS)}', headers,
                      [[resolve(c, NUMS) for c in row] for row in rows], widths, font_pt)
        elif kind == 'figure':
            _, key, caption, spec = blk
            add_figure(doc, key, f'图 {NUMS["fig"][key]} {resolve(caption, NUMS)}', spec)
        elif kind == 'code':
            add_code(doc, resolve(blk[1], NUMS))
        else:
            raise ValueError(f'未知块类型：{kind}')
    doc.save(OUT)
    return OUT


CHAPTER, NUMS = number_items()

if __name__ == '__main__':
    out = build()
    print(f'图 {len(NUMS["fig"])} 张，表 {len(NUMS["tab"])} 张')
    print(f'输出：{out}')
