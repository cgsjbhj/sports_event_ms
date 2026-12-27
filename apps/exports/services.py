"""数据导出的业务规则（F-22，以及后续阶段的 F-19、F-23）。

把业务数据写成 Excel 文件（.xlsx），方案 3.1 节选定的库是 openpyxl。
"""

from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_HEADER_FONT = Font(bold=True)
_HEADER_FILL = PatternFill("solid", fgColor="F2F2F2")
_HEADER_ALIGN = Alignment(horizontal="center", vertical="center")
_EDGE = Side(style="thin", color="BFBFBF")
_BORDER = Border(left=_EDGE, right=_EDGE, top=_EDGE, bottom=_EDGE)


class ExportService:
    @staticmethod
    def registrations(queryset):
        """把报名记录写成 Excel 文件（F-22），返回文件内容（字节）。

        一行一条报名，按比赛项目、提交时间排列。
        """
        rows = [
            [
                index,
                reg.reg_no,
                reg.user.student_no or "",
                reg.user.real_name,
                # 报名时填写的单位；没有填写时取账号上的单位
                reg.unit or reg.user.unit or "",
                reg.user.phone or "",
                reg.item.event.name,
                reg.item.group_name,
                reg.item.name,
                timezone.localtime(reg.submitted_at).strftime("%Y-%m-%d %H:%M"),
                reg.status,
                reg.review_remark or "",
            ]
            for index, reg in enumerate(
                queryset.select_related("item__event", "user").order_by(
                    "item_id", "submitted_at", "pk"
                ),
                start=1,
            )
        ]
        sheet = _new_sheet(
            [
                "序号",
                "报名编号",
                "学号",
                "姓名",
                "学院 / 单位",
                "联系电话",
                "赛事",
                "组别",
                "比赛项目",
                "提交时间",
                "审核状态",
                "审核意见",
            ],
            [6, 18, 14, 12, 20, 16, 30, 10, 16, 18, 10, 24],
            rows,
            title="报名表",
        )
        buffer = BytesIO()
        sheet.parent.save(buffer)
        return buffer.getvalue()


def _new_sheet(header, widths, rows, title):
    """建一张带表头样式、列宽、冻结首行与筛选的工作表"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    for column, width in enumerate(widths, start=1):
        letter = get_column_letter(column)
        sheet.column_dimensions[letter].width = width
        sheet[f"{letter}1"].font = _HEADER_FONT
        sheet[f"{letter}1"].fill = _HEADER_FILL
        sheet[f"{letter}1"].alignment = _HEADER_ALIGN
    for row in sheet.iter_rows(min_row=1, max_row=len(rows) + 1, max_col=len(header)):
        for cell in row:
            cell.border = _BORDER
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(header))}{len(rows) + 1}"
    return sheet
