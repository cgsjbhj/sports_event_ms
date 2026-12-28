"""F-23 赛程表导出（需要 export.data）：GET /api/v1/exports/schedules。
按赛事导出，可再按项目、比赛日缩小范围；权限与入参校验见三个导出接口共用的 ExportContractTests。"""

from apps.events.tests.helpers import days_from_today, make_registration
from apps.exports.tests.helpers import (
    EXPORT_SCHEDULES_URL,
    ExportApiTest,
    ExportContractTests,
    rows_of,
    sheet_of,
)
from apps.registrations.models import Registration
from apps.schedules.tests.helpers import at, make_schedule

DAY = 10
HEADER = [
    "序号",
    "赛程编号",
    "比赛日期",
    "开始时间",
    "赛事",
    "组别",
    "比赛项目",
    "轮次",
    "场地",
    "预计时长（分钟）",
    "录入裁判",
    "参赛人数",
    "赛程发布",
    "成绩状态",
]
APPROVED = Registration.Status.APPROVED


def date_of(days):
    """相对今天偏移 days 天的日期，如 2026-11-14"""
    return days_from_today(days).isoformat()


def expected(schedule, index, date, time, judge, participants, published, result_status):
    """赛程表里的一行。没有指定裁判时 judge 传 None（空白单元格读回来是 None）"""
    return [
        index,
        schedule.schedule_no,
        date,
        time,
        schedule.item.event.name,
        schedule.item.group_name,
        schedule.item.name,
        schedule.round_label,
        schedule.venue,
        schedule.duration_minutes,
        judge,
        participants,
        published,
        result_status,
    ]


def schedule_nos(response):
    return [row[1] for row in rows_of(response)]


class ScheduleExportTest(ExportApiTest):
    """在 ExportApiTest 的数据集上另有 4 场赛程。
    创建的次序故意与开始时间的先后不同（b、other、jump、a），主键顺序与开始时间顺序不一致，
    排序一旦丢失用例才会失败。

    - a：100 米 预赛 第 1 组，第 1 个比赛日 09:00，径赛跑道，judge01 执裁，已发布；
      张伟、李娜 2 人参加
    - b：100 米 预赛 第 2 组，第 1 个比赛日 10:00，第二跑道，没有指定裁判，未发布；
      王芳 1 人参加，成绩录入中
    - jump：跳远 决赛，第 2 个比赛日 14:00，田赛区，judge01 执裁，已发布；没有人参加
    - other：冬季长跑赛 5 公里 决赛，开赛日 09:00，已发布
    """

    URL = EXPORT_SCHEDULES_URL

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        entries = {
            user: make_registration(user, cls.sprint, status=APPROVED, reviewer=cls.admin)
            for user in (cls.zhang, cls.li, cls.wang)
        }
        cls.b = make_schedule(
            cls.sprint,
            at(DAY, 10),
            None,
            heat_no=2,
            venue="第二跑道",
            published=0,
            result_status="录入中",
            participants=[entries[cls.wang]],
        )
        cls.other = make_schedule(cls.five_k, at(20), cls.judge, round="决赛", heat_no=0)
        cls.jump = make_schedule(
            cls.long_jump, at(DAY + 1, 14), cls.judge, round="决赛", heat_no=0, venue="田赛区"
        )
        cls.a = make_schedule(
            cls.sprint, at(DAY), cls.judge, participants=[entries[cls.zhang], entries[cls.li]]
        )


class ExportFileTest(ScheduleExportTest):
    def test_响应头要求浏览器下载并给出中文文件名(self):
        disposition = self.export()["Content-Disposition"]
        self.assertTrue(disposition.startswith("attachment; filename=schedules_"))
        self.assertIn(
            "filename*=UTF-8''%E8%B5%9B%E7%A8%8B%E8%A1%A8_",
            disposition,
            "filename* 里是「赛程表_」",
        )

    def test_工作表名与表头(self):
        sheet = sheet_of(self.export())
        self.assertEqual(sheet.title, "赛程表")
        self.assertEqual([cell.value for cell in sheet[1]], HEADER)

    def test_导出所选赛事的全部赛程并按开始时间与组别排列(self):
        self.assertEqual(
            rows_of(self.export()),
            [
                expected(
                    self.a, 1, date_of(DAY), "09:00", self.judge.real_name, 2, "已发布", "未录入"
                ),
                expected(self.b, 2, date_of(DAY), "10:00", None, 1, "未发布", "录入中"),
                expected(
                    self.jump,
                    3,
                    date_of(DAY + 1),
                    "14:00",
                    self.judge.real_name,
                    0,
                    "已发布",
                    "未录入",
                ),
            ],
        )

    def test_未发布的赛程也在内(self):
        self.assertEqual(
            [row[12] for row in rows_of(self.export())], ["已发布", "未发布", "已发布"]
        )

    def test_没有指定裁判时留空(self):
        self.assertIsNone(rows_of(self.export())[1][10])

    def test_序号从1开始连续(self):
        self.assertEqual([row[0] for row in rows_of(self.export())], [1, 2, 3])


class ExportFilterTest(ScheduleExportTest):
    def test_按项目缩小范围(self):
        self.assertEqual(
            schedule_nos(self.export(item_id=self.sprint.pk)),
            [self.a.schedule_no, self.b.schedule_no],
        )

    def test_按比赛日缩小范围(self):
        self.assertEqual(
            schedule_nos(self.export(date=date_of(DAY))), [self.a.schedule_no, self.b.schedule_no]
        )
        self.assertEqual(schedule_nos(self.export(date=date_of(DAY + 1))), [self.jump.schedule_no])

    def test_项目与比赛日一起筛选(self):
        response = self.export(item_id=self.sprint.pk, date=date_of(DAY + 1))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response), [])

    def test_导出另一场赛事(self):
        response = self.client.get(self.URL, {"event_id": self.winter_run.pk})
        self.assertEqual(schedule_nos(response), [self.other.schedule_no])

    def test_日期值非法时400并指向date(self):
        self.assertFieldError(self.export(date="11-14"), "date")


class ExportContractTest(ExportContractTests, ScheduleExportTest):
    """三个导出接口共用的契约用例"""
