"""F-22 报名表导出（需要 export.data）：GET /api/v1/exports/registrations。
权限、入参校验与出错时的响应体见三个导出接口共用的 ExportContractTests。"""

from datetime import timedelta

from django.utils import timezone

from apps.events.tests.helpers import make_registration
from apps.exports.tests.helpers import (
    EXPORT_REGISTRATIONS_URL,
    ExportApiTest,
    ExportContractTests,
    local_time,
    rows_of,
    sheet_of,
)
from apps.registrations.models import Registration

HEADER = [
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
]
APPROVED, REJECTED = Registration.Status.APPROVED, Registration.Status.REJECTED


class RegistrationExportTest(ExportApiTest):
    """在 ExportApiTest 的数据集上另造 4 条报名：
    秋季运动会·100 米：张伟（待审核，报名时填的单位是信息工程学院）、
                      李娜（已通过，报名时没填单位）
    秋季运动会·跳远：王芳（已驳回，意见「不符合参赛条件」）
    冬季长跑赛·5 公里：张伟（待审核）
    """

    URL = EXPORT_REGISTRATIONS_URL

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.zhang_sprint = make_registration(
            cls.zhang, cls.sprint, reg_no="BM20261103021", unit="信息工程学院"
        )
        cls.li_sprint = make_registration(
            cls.li,
            cls.sprint,
            reg_no="BM20261103117",
            unit=None,
            status=APPROVED,
            reviewer=cls.admin,
            remark="通过",
        )
        cls.wang_jump = make_registration(
            cls.wang,
            cls.long_jump,
            reg_no="BM20261112093",
            status=REJECTED,
            reviewer=cls.admin,
            remark="不符合参赛条件",
        )
        # 提交时间依次相差一小时，排序不依赖插入时的时钟精度
        base = timezone.now().replace(microsecond=0)
        for registration, hours in ((cls.zhang_sprint, 2), (cls.li_sprint, 1), (cls.wang_jump, 0)):
            registration.submitted_at = base - timedelta(hours=hours)
            registration.save(update_fields=["submitted_at"])
        make_registration(cls.zhang, cls.five_k, reg_no="BM20261112015")


class ExportFileTest(RegistrationExportTest):
    def test_响应头要求浏览器下载并给出中文文件名(self):
        disposition = self.export()["Content-Disposition"]
        self.assertTrue(disposition.startswith("attachment; filename=registrations_"))
        self.assertIn(
            "filename*=UTF-8''%E6%8A%A5%E5%90%8D%E8%A1%A8_",
            disposition,
            "filename* 里是「报名表_」",
        )

    def test_工作表名与表头(self):
        sheet = sheet_of(self.export())
        self.assertEqual(sheet.title, "报名表")
        self.assertEqual([cell.value for cell in sheet[1]], HEADER)

    def test_只导出所选赛事的报名(self):
        self.assertEqual(
            len(rows_of(self.export())), 3, "秋季运动会共 3 条，另一场赛事的 1 条不在内"
        )

    def test_一行的内容(self):
        row = rows_of(self.export())[0]
        self.assertEqual(
            row,
            [
                1,
                "BM20261103021",
                "20230001",
                "张伟",
                "信息工程学院",
                "13812345678",
                "2026 年校秋季田径运动会",
                "男子组",
                "男子 100 米",
                local_time(self.zhang_sprint.submitted_at),
                "待审核",
                None,
            ],
        )

    def test_没有填单位的报名导出账号上的单位(self):
        row = rows_of(self.export())[1]
        self.assertEqual(row[4], "机械工程学院", "李娜报名时没填单位，取账号上的")

    def test_报名时填写的单位优先于账号上的单位(self):
        self.assertEqual(rows_of(self.export())[0][4], "信息工程学院", "张伟账号上的单位是体育学院")

    def test_已审核的报名带审核状态与意见(self):
        rows = rows_of(self.export())
        self.assertEqual(rows[1][10:], ["已通过", "通过"])
        self.assertEqual(rows[2][10:], ["已驳回", "不符合参赛条件"])

    def test_没有联系电话时留空(self):
        self.assertIsNone(rows_of(self.export())[2][5])

    def test_序号从1开始连续(self):
        self.assertEqual([row[0] for row in rows_of(self.export())], [1, 2, 3])

    def test_按比赛项目与提交时间排列(self):
        self.assertEqual(
            [row[1] for row in rows_of(self.export())],
            ["BM20261103021", "BM20261103117", "BM20261112093"],
        )


class ExportFilterTest(RegistrationExportTest):
    def test_按项目缩小范围(self):
        rows = rows_of(self.export(item_id=self.long_jump.pk))
        self.assertEqual([row[1] for row in rows], ["BM20261112093"])

    def test_按审核状态缩小范围(self):
        rows = rows_of(self.export(status="已通过"))
        self.assertEqual([row[1] for row in rows], ["BM20261103117"])

    def test_项目与状态一起筛选(self):
        rows = rows_of(self.export(item_id=self.sprint.pk, status="待审核"))
        self.assertEqual([row[1] for row in rows], ["BM20261103021"])

    def test_没有符合条件的报名时只有表头(self):
        response = self.export(status="已驳回", item_id=self.sprint.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response), [])

    def test_导出另一场赛事(self):
        response = self.client.get(self.URL, {"event_id": self.winter_run.pk})
        self.assertEqual([row[1] for row in rows_of(response)], ["BM20261112015"])


class ExportContractTest(ExportContractTests, RegistrationExportTest):
    def test_状态值非法时400并指向status(self):
        self.assertFieldError(self.export(status="全部"), "status")
