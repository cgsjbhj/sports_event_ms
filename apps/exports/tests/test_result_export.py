"""F-19 成绩表导出（需要 export.data）：GET /api/v1/exports/results。
按赛事导出，可再按项目、成绩状态缩小范围。
权限与入参校验见三个导出接口共用的 ExportContractTests。"""

from django.utils import timezone

from apps.accounts.tests.helpers import make_athlete
from apps.events.tests.helpers import make_registration
from apps.exports.tests.helpers import (
    EXPORT_RESULTS_URL,
    ExportApiTest,
    ExportContractTests,
    local_time,
    rows_of,
    sheet_of,
)
from apps.registrations.models import Registration
from apps.results.services import ResultService
from apps.schedules.models import Schedule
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
    "姓名",
    "学号",
    "学院 / 单位",
    "成绩",
    "成绩单位",
    "名次",
    "得分",
    "备注",
    "成绩状态",
]
APPROVED = Registration.Status.APPROVED
NORMAL = "正常"
ENTERING = "录入中"


def record(schedule, scores, status):
    """给一场赛程填上成绩并置为指定的成绩状态，相当于裁判提交（或只保存）。

    scores 是 {报名: (成绩, 备注)}。成绩状态为「录入中」时不排名：裁判只保存时没有名次。
    """
    for registration, (score, remark) in scores.items():
        schedule.results.filter(registration=registration).update(
            score=score, remark=remark, entered_at=timezone.now()
        )
    if status != ENTERING:
        ResultService.rank(schedule)
    Schedule.objects.filter(pk=schedule.pk).update(result_status=status)


def expected(schedule, index, name, student_no, unit, score, rank, points, remark, status):
    """成绩表里的一行。空值传 None（空白单元格读回来是 None）"""
    return [
        index,
        schedule.schedule_no,
        local_time(schedule.start_time, "%Y-%m-%d"),
        local_time(schedule.start_time, "%H:%M"),
        schedule.item.event.name,
        schedule.item.group_name,
        schedule.item.name,
        schedule.round_label,
        name,
        student_no,
        unit,
        score,
        schedule.item.unit,
        rank,
        points,
        remark,
        status,
    ]


def names(response):
    return [row[8] for row in rows_of(response)]


class ResultExportTest(ExportApiTest):
    """在 ExportApiTest 的数据集上另造 7 名运动员、秋季运动会的 3 场赛程与冬季长跑赛的 1 场。
    赛程创建的次序故意与开始时间的先后不同（b、c、a），主键顺序与开始时间顺序不一致。

    - a：100 米 预赛 第 1 组，第 1 个比赛日 09:00，judge01 执裁，赛程已发布、成绩待发布。5 人参加：
      李娜 11.2（第 1 名）、张伟 11.5（第 2 名）、王芳 13（第 3 名）、赵六 弃权、钱七 没有录
    - b：跳远 决赛，第 1 个比赛日 14:00，赛程未发布、成绩已发布。2 人参加：
      孙八 7.25（第 1 名）、周九 6.1（第 2 名）
    - c：100 米 预赛 第 2 组，第 2 个比赛日 09:00，judge01 执裁，赛程已发布、成绩录入中。
      2 人参加：吴十 11.9、郑十一 没有录
    - other：冬季长跑赛 5 公里 决赛，成绩已发布。冯十二 1500（第 1 名）
    """

    URL = EXPORT_RESULTS_URL

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        extra = [
            make_athlete(f"athlete{index:02d}", real_name=name, student_no=f"2023{index:04d}")
            for index, name in enumerate(
                ("赵六", "钱七", "孙八", "周九", "吴十", "郑十一", "冯十二"), start=4
            )
        ]
        cls.zhao, cls.qi, cls.sun, cls.zhou, cls.wu, cls.zheng, cls.feng = extra

        def entry(user, item, unit="信息工程学院"):
            """造一条已通过的报名"""
            return make_registration(user, item, status=APPROVED, reviewer=cls.admin, unit=unit)

        cls.sun_entry, cls.zhou_entry = (
            entry(cls.sun, cls.long_jump),
            entry(cls.zhou, cls.long_jump),
        )
        cls.b = make_schedule(
            cls.long_jump,
            at(DAY, 14),
            cls.judge,
            round="决赛",
            heat_no=0,
            venue="田赛区",
            published=0,
            participants=[cls.sun_entry, cls.zhou_entry],
        )
        cls.wu_entry, cls.zheng_entry = entry(cls.wu, cls.sprint), entry(cls.zheng, cls.sprint)
        cls.c = make_schedule(
            cls.sprint,
            at(DAY + 1),
            cls.judge,
            heat_no=2,
            participants=[cls.wu_entry, cls.zheng_entry],
        )
        # 李娜报名时没有填单位，其余人都填了信息工程学院
        cls.li_entry = entry(cls.li, cls.sprint, unit=None)
        cls.zhang_entry, cls.wang_entry = entry(cls.zhang, cls.sprint), entry(cls.wang, cls.sprint)
        cls.zhao_entry, cls.qi_entry = entry(cls.zhao, cls.sprint), entry(cls.qi, cls.sprint)
        cls.a = make_schedule(
            cls.sprint,
            at(DAY),
            cls.judge,
            participants=[
                cls.li_entry,
                cls.zhang_entry,
                cls.wang_entry,
                cls.zhao_entry,
                cls.qi_entry,
            ],
        )
        cls.feng_entry = entry(cls.feng, cls.five_k)
        cls.other = make_schedule(
            cls.five_k, at(20), cls.judge, round="决赛", heat_no=0, participants=[cls.feng_entry]
        )

        record(
            cls.a,
            {
                cls.li_entry: ("11.2", NORMAL),
                cls.zhang_entry: ("11.5", NORMAL),
                cls.wang_entry: ("13", NORMAL),
                cls.zhao_entry: (None, "弃权"),
            },
            "待发布",
        )
        record(cls.b, {cls.sun_entry: ("7.25", NORMAL), cls.zhou_entry: ("6.1", NORMAL)}, "已发布")
        record(cls.c, {cls.wu_entry: ("11.9", NORMAL)}, ENTERING)
        record(cls.other, {cls.feng_entry: ("1500", NORMAL)}, "已发布")


class ExportFileTest(ResultExportTest):
    def test_响应头要求浏览器下载并给出中文文件名(self):
        disposition = self.export()["Content-Disposition"]
        self.assertTrue(disposition.startswith("attachment; filename=results_"))
        self.assertIn(
            "filename*=UTF-8''%E6%88%90%E7%BB%A9%E8%A1%A8_",
            disposition,
            "filename* 里是「成绩表_」",
        )

    def test_工作表名与表头(self):
        sheet = sheet_of(self.export())
        self.assertEqual(sheet.title, "成绩表")
        self.assertEqual([cell.value for cell in sheet[1]], HEADER)

    def test_缺省导出待发布与已发布的成绩(self):
        """成绩录入中的 c、还没有成绩的赛事不在内；赛程未发布但成绩已发布的 b 在内"""
        self.assertEqual(
            [(row[1], row[8]) for row in rows_of(self.export())],
            [
                (self.a.schedule_no, "李娜"),
                (self.a.schedule_no, "张伟"),
                (self.a.schedule_no, "王芳"),
                (self.a.schedule_no, "赵六"),
                (self.b.schedule_no, "孙八"),
                (self.b.schedule_no, "周九"),
            ],
        )

    def test_径赛一行的内容(self):
        self.assertEqual(
            rows_of(self.export())[0],
            expected(
                self.a,
                1,
                "李娜",
                self.li.student_no,
                "机械工程学院",
                "11.2",
                1,
                9,
                "正常",
                "待发布",
            ),
        )

    def test_田赛一行的内容(self):
        self.assertEqual(
            rows_of(self.export())[4],
            expected(
                self.b,
                5,
                "孙八",
                self.sun.student_no,
                "信息工程学院",
                "7.25",
                1,
                9,
                "正常",
                "已发布",
            ),
        )

    def test_同一场里按名次排列_弃权的排在最后(self):
        rows = [row for row in rows_of(self.export()) if row[1] == self.a.schedule_no]
        self.assertEqual([row[8] for row in rows], ["李娜", "张伟", "王芳", "赵六"])
        self.assertEqual([row[13] for row in rows], [1, 2, 3, None])
        self.assertEqual([row[14] for row in rows], [9, 7, 6, 0])

    def test_既没有成绩备注也是正常的运动员不写(self):
        self.assertEqual(names(self.export()).count("钱七"), 0)

    def test_弃权的行成绩与名次留空(self):
        self.assertEqual(rows_of(self.export())[3][11:16], [None, "秒", None, 0, "弃权"])

    def test_成绩去掉末尾多余的0(self):
        self.assertEqual(
            [row[11] for row in rows_of(self.export())], ["11.2", "11.5", "13", None, "7.25", "6.1"]
        )

    def test_没有填写单位的报名导出账号上的单位(self):
        self.assertEqual(rows_of(self.export())[0][10], "机械工程学院", "李娜报名时没填单位")

    def test_报名时填写的单位优先于账号上的单位(self):
        self.assertEqual(
            rows_of(self.export())[1][10], "信息工程学院", "张伟账号上的单位是体育学院"
        )

    def test_序号从1开始连续(self):
        self.assertEqual([row[0] for row in rows_of(self.export())], [1, 2, 3, 4, 5, 6])


class ExportFilterTest(ResultExportTest):
    def test_按项目缩小范围(self):
        self.assertEqual(
            names(self.export(item_id=self.sprint.pk)), ["李娜", "张伟", "王芳", "赵六"]
        )

    def test_只导出已发布的(self):
        self.assertEqual(names(self.export(status="已发布")), ["孙八", "周九"])

    def test_只导出待发布的(self):
        self.assertEqual(names(self.export(status="待发布")), ["李娜", "张伟", "王芳", "赵六"])

    def test_导出录入中的成绩时没有名次(self):
        self.assertEqual(
            rows_of(self.export(status=ENTERING)),
            [
                expected(
                    self.c,
                    1,
                    "吴十",
                    self.wu.student_no,
                    "信息工程学院",
                    "11.9",
                    None,
                    0,
                    "正常",
                    ENTERING,
                )
            ],
        )

    def test_项目与状态一起筛选(self):
        response = self.export(item_id=self.sprint.pk, status="已发布")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response), [])

    def test_没有符合条件的成绩时只有表头(self):
        response = self.export(status="已撤回")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response), [])

    def test_导出另一场赛事(self):
        response = self.client.get(self.URL, {"event_id": self.winter_run.pk})
        self.assertEqual(
            rows_of(response),
            [
                expected(
                    self.other,
                    1,
                    "冯十二",
                    self.feng.student_no,
                    "信息工程学院",
                    "1500",
                    1,
                    9,
                    "正常",
                    "已发布",
                )
            ],
        )


class ExportContractTest(ExportContractTests, ResultExportTest):
    """三个导出接口共用的契约用例，外加成绩状态这一项"""

    def test_状态值非法时400并指向status(self):
        self.assertFieldError(self.export(status="全部"), "status")

    def test_成绩状态为未录入时400并指向status(self):
        self.assertFieldError(self.export(status="未录入"), "status")
