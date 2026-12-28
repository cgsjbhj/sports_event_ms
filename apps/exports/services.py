"""数据导出的业务规则（F-22 报名表、F-23 赛程表、F-19 成绩表）。

把业务数据写成 Excel 文件（.xlsx），方案 3.1 节选定的库是 openpyxl。
"""

from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.results.models import Result
from apps.results.serializers import format_score

_HEADER_FONT = Font(bold=True)
_HEADER_FILL = PatternFill("solid", fgColor="F2F2F2")
_HEADER_ALIGN = Alignment(horizontal="center", vertical="center")
_EDGE = Side(style="thin", color="BFBFBF")
_BORDER = Border(left=_EDGE, right=_EDGE, top=_EDGE, bottom=_EDGE)

REGISTRATION_COLUMNS = [
    ("序号", 6),
    ("报名编号", 18),
    ("学号", 14),
    ("姓名", 12),
    ("学院 / 单位", 20),
    ("联系电话", 16),
    ("赛事", 30),
    ("组别", 10),
    ("比赛项目", 16),
    ("提交时间", 18),
    ("审核状态", 10),
    ("审核意见", 24),
]

SCHEDULE_COLUMNS = [
    ("序号", 6),
    ("赛程编号", 18),
    ("比赛日期", 12),
    ("开始时间", 10),
    ("赛事", 28),
    ("组别", 10),
    ("比赛项目", 16),
    ("轮次", 12),
    ("场地", 14),
    ("预计时长（分钟）", 10),
    ("录入裁判", 12),
    ("参赛人数", 10),
    ("赛程发布", 10),
    ("成绩状态", 10),
]

RESULT_COLUMNS = [
    ("序号", 6),
    ("赛程编号", 18),
    ("比赛日期", 12),
    ("开始时间", 10),
    ("赛事", 24),
    ("组别", 10),
    ("比赛项目", 16),
    ("轮次", 12),
    ("姓名", 12),
    ("学号", 14),
    ("学院 / 单位", 20),
    ("成绩", 10),
    ("成绩单位", 10),
    ("名次", 8),
    ("得分", 8),
    ("备注", 8),
    ("成绩状态", 10),
]


def _local(moment, pattern="%Y-%m-%d %H:%M"):
    """北京时间"""
    return timezone.localtime(moment).strftime(pattern)


def _unit_of(registration):
    """报名时填写的单位；没有填写时取账号上的单位"""
    return registration.unit or registration.user.unit or ""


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
                _unit_of(reg),
                reg.user.phone or "",
                reg.item.event.name,
                reg.item.group_name,
                reg.item.name,
                _local(reg.submitted_at),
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
        return _xlsx("报名表", REGISTRATION_COLUMNS, rows)

    @staticmethod
    def schedules(queryset):
        """把赛程写成 Excel 文件（F-23），返回文件内容（字节）。

        一行一场赛程，按开始时间、组别排列。未发布的赛程也在内，供管理员核对。
        """
        rows = [
            [
                index,
                schedule.schedule_no,
                _local(schedule.start_time, "%Y-%m-%d"),
                _local(schedule.start_time, "%H:%M"),
                schedule.item.event.name,
                schedule.item.group_name,
                schedule.item.name,
                schedule.round_label,
                schedule.venue,
                schedule.duration_minutes,
                schedule.judge.real_name if schedule.judge else "",
                schedule.participant_count,
                "已发布" if schedule.published == 1 else "未发布",
                schedule.result_status,
            ]
            for index, schedule in enumerate(
                queryset.with_counts()
                .select_related("item__event", "judge")
                .order_by("start_time", "heat_no", "pk"),
                start=1,
            )
        ]
        return _xlsx("赛程表", SCHEDULE_COLUMNS, rows)

    @staticmethod
    def results(schedules):
        """把各场赛程的成绩写成 Excel 文件（F-19），返回文件内容（字节）。

        一行一名运动员，按赛程的开始时间排列。同一场里有名次的排在前面（按名次），
        弃权、犯规的排在后面；既没有成绩、备注也是正常的空行不写。
        """
        rows = []
        for schedule in schedules.select_related("item__event", "judge").order_by(
            "start_time", "heat_no", "pk"
        ):
            recorded = [
                result
                for result in schedule.results.select_related("registration__user")
                if result.score is not None or result.remark != Result.Remark.NORMAL
            ]
            ranked = sorted(
                (result for result in recorded if result.remark == Result.Remark.NORMAL),
                key=lambda result: result.rank or 0,
            )
            unranked = [result for result in recorded if result.remark != Result.Remark.NORMAL]
            for result in ranked + unranked:
                registration = result.registration
                rows.append(
                    [
                        len(rows) + 1,
                        schedule.schedule_no,
                        _local(schedule.start_time, "%Y-%m-%d"),
                        _local(schedule.start_time, "%H:%M"),
                        schedule.item.event.name,
                        schedule.item.group_name,
                        schedule.item.name,
                        schedule.round_label,
                        registration.user.real_name,
                        registration.user.student_no or "",
                        _unit_of(registration),
                        format_score(result.score) or "",
                        schedule.item.unit,
                        result.rank or "",
                        result.points,
                        result.remark,
                        schedule.result_status,
                    ]
                )
        return _xlsx("成绩表", RESULT_COLUMNS, rows)


def _xlsx(title, columns, rows):
    """建一张工作表并返回整个工作簿的内容（字节）。

    columns 是 [(表头, 列宽)]；带表头样式、冻结首行与筛选。
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    sheet.append([header for header, _ in columns])
    for row in rows:
        sheet.append(row)
    for column, (_, width) in enumerate(columns, start=1):
        letter = get_column_letter(column)
        sheet.column_dimensions[letter].width = width
        sheet[f"{letter}1"].font = _HEADER_FONT
        sheet[f"{letter}1"].fill = _HEADER_FILL
        sheet[f"{letter}1"].alignment = _HEADER_ALIGN
    for row in sheet.iter_rows(min_row=1, max_row=len(rows) + 1, max_col=len(columns)):
        for cell in row:
            cell.border = _BORDER
    sheet.freeze_panes = "A2"
    last = f"{get_column_letter(len(columns))}{len(rows) + 1}"
    sheet.auto_filter.ref = f"A1:{last}"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
