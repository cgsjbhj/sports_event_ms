"""F-04 账号维护与角色分配（管理员身份）：/api/v1/users 系列接口。"""

from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.accounts.tests.helpers import (
    DEFAULT_PASSWORD,
    LOGIN_URL,
    USERS_URL,
    EnvelopeAssertions,
    bearer,
    detail_url,
    make_admin,
    make_athlete,
    make_judge,
    status_url,
)

MISSING_ID = 999999


def judge_payload(**overrides):
    """一份合法的新增裁判请求体"""
    payload = {
        "username": "judge09",
        "password": DEFAULT_PASSWORD,
        "real_name": "新裁判",
        "role": "judge",
    }
    payload.update(overrides)
    return payload


def account_payload(user, **overrides):
    """针对某个用户的全量 PUT 请求体，密码留空表示不改"""
    payload = {
        "real_name": user.real_name,
        "role": user.role.code,
        "student_no": user.student_no or "",
        "unit": user.unit or "",
        "phone": user.phone or "",
        "password": "",
    }
    payload.update(overrides)
    return payload


class AdminApiTest(APITestCase, EnvelopeAssertions):
    """以管理员身份调用接口；数据集：1 管理员、2 裁判（1 个禁用）、10 运动员，共 13 人"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge01 = make_judge("judge01", real_name="李裁判", phone="13900000001")
        cls.judge02 = make_judge(
            "judge02", real_name="王裁判", phone="13900000002", status=User.Status.DISABLED
        )
        cls.athletes = [
            make_athlete(
                f"athlete{i:02d}",
                real_name=f"运动员{i:02d}",
                student_no=f"2023{i:04d}",
                phone=f"138{i:08d}",
            )
            for i in range(1, 11)
        ]

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))


class UserListTest(AdminApiTest):
    def test_data含count_next_previous_results(self):
        data = self.assertSuccess(self.client.get(USERS_URL))
        self.assertEqual(
            set(data), {"count", "next", "previous", "results"}, "分页 data 的键应符合方案 6.1 节"
        )

    def test_results里的用户含全部字段且不含密码(self):
        user = self.assertSuccess(self.client.get(USERS_URL))["results"][0]
        for key in (
            "id",
            "username",
            "real_name",
            "role",
            "role_name",
            "student_no",
            "unit",
            "phone",
            "status",
            "status_label",
            "created_at",
        ):
            self.assertIn(key, user, f"用户对象缺少字段 {key}")
        self.assertNotIn("password", user, "用户列表不应暴露密码")

    def test_列表里的用户对象不含permissions字段(self):
        user = self.assertSuccess(self.client.get(USERS_URL))["results"][0]
        self.assertNotIn("permissions", user, "权限码只在登录与 /auth/me 里给出，列表保持轻量")

    def test_默认每页10条且count为用户总数(self):
        data = self.assertSuccess(self.client.get(USERS_URL))
        self.assertEqual(data["count"], 13, "count 应是筛选条件下的用户总数")
        self.assertEqual(len(data["results"]), 10, "默认每页 10 条")
        self.assertEqual(data["next"], "/api/v1/users?page=2", "next 应是相对地址")
        self.assertIsNone(data["previous"], "第一页没有 previous")

    def test_第二页返回剩余用户且previous指回第一页(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?page=2"))
        self.assertEqual(len(data["results"]), 3, "13 人分两页，第二页 3 条")
        self.assertIsNone(data["next"], "最后一页没有 next")
        self.assertEqual(data["previous"], "/api/v1/users", "第二页的 previous 应指回第一页")

    def test_各页合起来恰为全部用户且不重复(self):
        pages = [self.assertSuccess(self.client.get(f"{USERS_URL}?page={n}")) for n in (1, 2)]
        ids = [{user["id"] for user in page["results"]} for page in pages]
        self.assertFalse(ids[0] & ids[1], "同一用户不应出现在两页里")
        self.assertEqual(
            ids[0] | ids[1], set(User.objects.values_list("pk", flat=True)), "分页不应丢用户"
        )

    def test_page_size改变每页条数且翻页链接保留它(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?page_size=5"))
        self.assertEqual(len(data["results"]), 5)
        self.assertEqual(data["next"], "/api/v1/users?page=2&page_size=5", "翻页不应丢失每页条数")
        self.assertIsNone(data["previous"])

    def test_页码超出范围返回404(self):
        self.assertEnvelope(self.client.get(f"{USERS_URL}?page=99"), 404)

    def test_按角色筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?role=judge"))
        self.assertEqual(data["count"], 2)
        self.assertEqual({user["username"] for user in data["results"]}, {"judge01", "judge02"})

    def test_按状态筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?status=0"))
        self.assertEqual(data["count"], 1, "数据集里只有 judge02 被禁用")
        self.assertEqual({user["username"] for user in data["results"]}, {"judge02"})

    def test_按启用状态筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?status=1"))
        self.assertEqual(data["count"], 12, "数据集里其余 12 人都启用")

    def test_按姓名关键字筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?keyword=裁判"))
        self.assertEqual({user["username"] for user in data["results"]}, {"judge01", "judge02"})

    def test_按学号关键字筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?keyword=20230010"))
        self.assertEqual({user["username"] for user in data["results"]}, {"athlete10"})

    def test_按手机号关键字筛选(self):
        data = self.assertSuccess(self.client.get(f"{USERS_URL}?keyword=1390000"))
        self.assertEqual({user["username"] for user in data["results"]}, {"judge01", "judge02"})

    def test_非法角色值返回400(self):
        self.assertFieldError(self.client.get(f"{USERS_URL}?role=root"), "role")

    def test_非法状态值返回400(self):
        for value in ("abc", "2"):
            with self.subTest(value=value):
                self.assertFieldError(self.client.get(f"{USERS_URL}?status={value}"), "status")

    def test_关键字超过50个字符返回400(self):
        self.assertFieldError(self.client.get(f"{USERS_URL}?keyword={'x' * 51}"), "keyword")


class UserCreateTest(AdminApiTest):
    def test_新增裁判返回201且角色为裁判(self):
        response = self.client.post(USERS_URL, judge_payload())
        data = self.assertSuccess(response, 201)
        self.assertEqual(data["role"], "judge")
        self.assertEqual(data["role_name"], "裁判")
        self.assertEqual(User.objects.get(username="judge09").role.code, "judge")

    def test_新增管理员返回201(self):
        response = self.client.post(USERS_URL, judge_payload(username="admin02", role="admin"))
        self.assertEqual(self.assertSuccess(response, 201)["role"], "admin")

    def test_新增运动员返回201(self):
        response = self.client.post(
            USERS_URL, judge_payload(username="athlete99", role="athlete", student_no="20230101")
        )
        self.assertEqual(self.assertSuccess(response, 201)["role"], "athlete")

    def test_新增用户默认启用(self):
        response = self.client.post(USERS_URL, judge_payload())
        data = self.assertSuccess(response, 201)
        self.assertEqual(data["status"], User.Status.ENABLED)
        self.assertEqual(data["status_label"], "启用")

    def test_新增用户的密码以哈希保存且可校验(self):
        self.client.post(USERS_URL, judge_payload())
        user = User.objects.get(username="judge09")
        self.assertNotEqual(user.password, DEFAULT_PASSWORD, "库里不应保存明文密码")
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))

    def test_运动员缺学号时400并指向student_no(self):
        for student_no in (None, ""):
            with self.subTest(student_no=student_no):
                payload = judge_payload(role="athlete")
                if student_no is not None:
                    payload["student_no"] = student_no
                self.assertFieldError(self.client.post(USERS_URL, payload), "student_no")

    def test_用户名重复时400并指向username(self):
        body = self.assertFieldError(
            self.client.post(USERS_URL, judge_payload(username="admin")), "username"
        )
        self.assertIn("该用户名已被使用", body["data"]["username"])

    def test_学号重复时400并指向student_no(self):
        body = self.assertFieldError(
            self.client.post(USERS_URL, judge_payload(role="athlete", student_no="20230001")),
            "student_no",
        )
        self.assertIn("该学号已被使用", body["data"]["student_no"])

    def test_角色不存在时400并指向role(self):
        self.assertFieldError(self.client.post(USERS_URL, judge_payload(role="root")), "role")

    def test_密码不符合策略时400(self):
        self.assertFieldError(
            self.client.post(USERS_URL, judge_payload(password="abcdefgh")), "password"
        )

    def test_缺少必填项时400并指向该字段(self):
        for field in ("username", "password", "real_name", "role"):
            payload = judge_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(USERS_URL, payload), field)


class UserUpdateTest(AdminApiTest):
    def test_PUT全量字段修改基本信息(self):
        target = self.athletes[0]
        payload = account_payload(
            target, real_name="新名字", unit="计算机学院", phone="13911112222"
        )
        data = self.assertSuccess(self.client.put(detail_url(target), payload))
        self.assertEqual(data["real_name"], "新名字")
        self.assertEqual(data["unit"], "计算机学院")
        self.assertEqual(data["phone"], "13911112222")
        target.refresh_from_db()
        self.assertEqual(target.real_name, "新名字", "修改应写入库")

    def test_修改角色分配(self):
        target = self.athletes[0]
        payload = account_payload(target, role="judge", student_no="")
        data = self.assertSuccess(self.client.put(detail_url(target), payload))
        self.assertEqual(data["role"], "judge")
        target.refresh_from_db()
        self.assertEqual(target.role.code, "judge", "角色分配应写入库")

    def test_密码留空不改密码(self):
        target = self.athletes[0]
        original = target.password
        self.assertSuccess(self.client.put(detail_url(target), account_payload(target)))
        target.refresh_from_db()
        self.assertEqual(target.password, original, "密码留空时不应改动哈希")
        self.assertTrue(target.check_password(DEFAULT_PASSWORD), "原密码仍应可用")

    def test_填写密码则改密码(self):
        target = self.athletes[0]
        self.assertSuccess(
            self.client.put(detail_url(target), account_payload(target, password="NewPass123!"))
        )
        target.refresh_from_db()
        self.assertTrue(target.check_password("NewPass123!"), "新密码应可用")
        self.assertFalse(target.check_password(DEFAULT_PASSWORD), "旧密码应失效")

    def test_新密码不符合策略时400(self):
        target = self.athletes[0]
        self.assertFieldError(
            self.client.put(detail_url(target), account_payload(target, password="abcdefgh")),
            "password",
        )

    def test_PUT缺少必填字段时400(self):
        target = self.athletes[0]
        for field in ("real_name", "role"):
            payload = account_payload(target)
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.put(detail_url(target), payload), field)

    def test_把运动员的学号清空时400(self):
        target = self.athletes[0]
        payload = account_payload(target, student_no="")
        self.assertFieldError(self.client.put(detail_url(target), payload), "student_no")

    def test_学号改成他人的学号时400(self):
        target, other = self.athletes[0], self.athletes[1]
        body = self.assertFieldError(
            self.client.put(
                detail_url(target), account_payload(target, student_no=other.student_no)
            ),
            "student_no",
        )
        self.assertIn("该学号已被使用", body["data"]["student_no"])

    def test_改成裁判后学号可清空(self):
        target = self.athletes[0]
        payload = account_payload(target, role="judge", student_no="")
        self.assertSuccess(self.client.put(detail_url(target), payload))
        target.refresh_from_db()
        self.assertIsNone(target.student_no, "裁判的学号留空应保存为 NULL")

    def test_管理员不能修改自己的角色(self):
        payload = account_payload(self.admin, role="judge")
        self.assertBusinessError(
            self.client.put(detail_url(self.admin), payload), "不能修改自己的角色", self.admin
        )
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role.code, "admin", "被拒绝的修改不应生效")

    def test_管理员可以修改自己的其他字段(self):
        payload = account_payload(self.admin, real_name="超级管理员")
        data = self.assertSuccess(self.client.put(detail_url(self.admin), payload))
        self.assertEqual(data["real_name"], "超级管理员")

    def test_操作不存在的用户返回404(self):
        self.assertEnvelope(self.client.put(f"{USERS_URL}/{MISSING_ID}", judge_payload()), 404)


class UserStatusTest(AdminApiTest):
    def test_禁用用户(self):
        target = self.athletes[0]
        data = self.assertSuccess(
            self.client.patch(status_url(target), {"status": User.Status.DISABLED})
        )
        self.assertEqual(data["status"], User.Status.DISABLED)
        self.assertEqual(data["status_label"], "禁用")
        target.refresh_from_db()
        self.assertFalse(target.is_active, "禁用应写入库")

    def test_禁用后该用户不能登录(self):
        self.client.patch(status_url(self.judge01), {"status": User.Status.DISABLED})
        response = self.client.post(
            LOGIN_URL, {"username": "judge01", "password": DEFAULT_PASSWORD}
        )
        self.assertEnvelope(response, 401, message="账号已被禁用，请联系管理员")

    def test_重新启用用户(self):
        data = self.assertSuccess(
            self.client.patch(status_url(self.judge02), {"status": User.Status.ENABLED})
        )
        self.assertEqual(data["status"], User.Status.ENABLED)
        self.assertEqual(data["status_label"], "启用")

    def test_状态值非法时400(self):
        for value in ("abc", 2):
            with self.subTest(value=value):
                self.assertFieldError(
                    self.client.patch(status_url(self.athletes[0]), {"status": value}), "status"
                )

    def test_管理员不能禁用自己(self):
        self.assertBusinessError(
            self.client.patch(status_url(self.admin), {"status": User.Status.DISABLED}),
            "不能禁用自己的账号",
            self.admin,
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active, "被拒绝的禁用不应生效")

    def test_操作不存在的用户返回404(self):
        self.assertEnvelope(
            self.client.patch(f"{USERS_URL}/{MISSING_ID}/status", {"status": 0}), 404
        )


class UserDeleteTest(AdminApiTest):
    def test_删除用户返回200且用户消失(self):
        target = self.athletes[0]
        self.assertSuccess(self.client.delete(detail_url(target)), 200, message="删除成功")
        self.assertFalse(User.objects.filter(pk=target.pk).exists(), "删除应写入库")

    def test_管理员不能删除自己(self):
        self.assertBusinessError(
            self.client.delete(detail_url(self.admin)), "不能删除自己的账号", self.admin
        )
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists(), "被拒绝的删除不应生效")

    def test_操作不存在的用户返回404(self):
        self.assertEnvelope(self.client.delete(f"{USERS_URL}/{MISSING_ID}"), 404)


class UserDetailMethodTest(AdminApiTest):
    """/users/{id} 只提供 PUT 与 DELETE（方案 6.2 节），其余方法应 405"""

    def test_不支持的方法返回405且code为405(self):
        for method in ("get", "patch"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    detail_url(self.athletes[0]), {"real_name": "x"}
                )
                self.assertEnvelope(response, 405)
