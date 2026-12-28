"""导出模块的测试辅助：地址、读取响应里的 Excel、三个导出接口共用的数据集与契约用例。"""

from io import BytesIO

from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.models import EventItem
from apps.events.tests.helpers import make_item, make_open_event

EXPORT_REGISTRATIONS_URL = "/api/v1/exports/registrations"
EXPORT_SCHEDULES_URL = "/api/v1/exports/schedules"
EXPORT_RESULTS_URL = "/api/v1/exports/results"
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def local_time(moment, pattern="%Y-%m-%d %H:%M"):
    return timezone.localtime(moment).strftime(pattern)


def sheet_of(response):
    return load_workbook(BytesIO(response.content)).active


def rows_of(response):
    """把响应里的 Excel 读成二维列表（不含表头）。Excel 里的空白单元格读回来是 None"""
    return [list(row) for row in sheet_of(response).iter_rows(min_row=2, values_only=True)]


class ExportApiTest(APITestCase, EnvelopeAssertions):
    """self.client 以管理员身份调用。

    数据集：管理员、裁判各 1 人，运动员 3 人；两场正在报名的赛事——秋季运动会下设 100 米、跳远
    （单位米、成绩大者名次在前），冬季长跑赛下设 5 公里。各导出接口的测试在此之上另造自己的数据。
    """

    # 导出接口的地址，各测试模块给出
    URL = ""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge = make_judge("judge01")
        cls.zhang = make_athlete(
            "athlete01",
            real_name="张伟",
            student_no="20230001",
            unit="体育学院",
            phone="13812345678",
        )
        cls.li = make_athlete(
            "athlete02",
            real_name="李娜",
            student_no="20230002",
            unit="机械工程学院",
            phone="13900000002",
        )
        cls.wang = make_athlete(
            "athlete03", real_name="王芳", student_no="20230003", unit="外国语学院"
        )
        cls.meet = make_open_event("2026 年校秋季田径运动会")
        cls.sprint = make_item(cls.meet, "男子 100 米")
        cls.long_jump = make_item(
            cls.meet, "男子跳远", unit=EventItem.Unit.METER, rank_rule=EventItem.RankRule.DESC
        )
        cls.winter_run = make_open_event("2026 年校园冬季长跑赛", start=20)
        cls.five_k = make_item(cls.winter_run, "男子 5 公里")

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def export(self, **params):
        """以秋季运动会为范围调用导出接口，params 是另外的筛选条件"""
        return self.client.get(self.URL, {"event_id": self.meet.pk, **params})


class ExportContractTests:
    """三个导出接口共用的契约用例：都声明数据导出权限，都按赛事导出、可再按项目缩小范围，
    出错时都返回统一响应体。自身不含数据集，与 ExportApiTest 的子类一起混入使用。
    """

    def test_导出返回xlsx文件(self):
        response = self.export()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], XLSX_CONTENT_TYPE)
        self.assertTrue(response.content.startswith(b"PK"), "xlsx 是 zip 格式，文件以 PK 开头")

    def test_未登录不能导出(self):
        response = APIClient().get(self.URL, {"event_id": self.meet.pk})
        self.assertEnvelope(response, 401, message="请先登录")

    def test_运动员不能导出(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.zhang))
        self.assertEnvelope(self.export(), 403)

    def test_裁判默认不能导出(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.export(), 403)

    def test_被授予数据导出权限的裁判可以导出(self):
        Role.objects.get(code="judge").permissions.add(Permission.objects.get(code="export.data"))
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEqual(self.export().status_code, 200)

    def test_权限被收回后下一次请求即被拒绝(self):
        role = Role.objects.get(code="judge")
        permission = Permission.objects.get(code="export.data")
        role.permissions.add(permission)
        role.permissions.remove(permission)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.export(), 403)

    def test_导出地址只提供GET(self):
        for method in ("post", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(self.URL, {"event_id": self.meet.pk})
                self.assertEnvelope(response, 405)

    def test_缺少赛事时400并指向event_id(self):
        self.assertFieldError(self.client.get(self.URL), "event_id")

    def test_赛事不存在时404(self):
        self.assertEnvelope(self.client.get(self.URL, {"event_id": 999999}), 404)

    def test_项目不存在时404(self):
        self.assertEnvelope(self.export(item_id=999999), 404)

    def test_项目不属于该赛事时400并指向item_id(self):
        self.assertFieldError(self.export(item_id=self.five_k.pk), "item_id")

    def test_出错时返回的是统一JSON响应体而不是文件(self):
        response = self.client.get(self.URL)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["code"], 400)
