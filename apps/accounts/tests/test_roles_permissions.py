"""角色与权限接口（RBAC）：GET /roles、GET /permissions、PUT /roles/{code}/permissions。

种子数据的默认分配：管理员全部，裁判只有成绩录入，运动员有在线报名、我的赛程查询、个人成绩查询。
"""

from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Permission, Role, RolePermission, User
from apps.accounts.tests.helpers import (
    ALL_CODES,
    ATHLETE_DEFAULT,
    JUDGE_DEFAULT,
    ME_URL,
    PERMISSIONS_URL,
    ROLES_URL,
    USERS_URL,
    EnvelopeAssertions,
    bearer,
    held_codes,
    make_admin,
    make_athlete,
    make_judge,
    role_permissions_url,
)

ROLE_ITEM_KEYS = {"id", "code", "name", "permissions", "fixed"}
PERMISSION_ITEM_KEYS = {"id", "code", "name", "module", "sort_order"}


def set_role_permissions(client, code, codes):
    """以 client 的身份设置角色的全量权限"""
    return client.put(role_permissions_url(code), {"permissions": codes})


def role_by_code(data, code):
    return next(item for item in data if item["code"] == code)


class RbacApiTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人；self.client 以管理员身份调用"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def grant(self, role_code, *codes):
        """直接在角色权限表里给角色加权限"""
        role = Role.objects.get(code=role_code)
        role.permissions.add(*Permission.objects.filter(code__in=codes))


class RoleListTest(RbacApiTest):
    def test_管理员获取全部角色(self):
        data = self.assertSuccess(self.client.get(ROLES_URL))
        codes = {item["code"] for item in data}
        self.assertEqual(codes, {"admin", "judge", "athlete"}, "应列出全部角色")

    def test_角色项含id_code_name_permissions_fixed(self):
        data = self.assertSuccess(self.client.get(ROLES_URL))
        for item in data:
            self.assertEqual(set(item), ROLE_ITEM_KEYS, f"角色 {item.get('code')} 的字段不符合约定")

    def test_管理员角色固定且有全部权限(self):
        item = role_by_code(self.assertSuccess(self.client.get(ROLES_URL)), "admin")
        self.assertTrue(item["fixed"], "管理员角色固定")
        self.assertEqual(item["permissions"], ALL_CODES, "管理员拥有全部权限")

    def test_裁判角色默认只有成绩录入且不固定(self):
        item = role_by_code(self.assertSuccess(self.client.get(ROLES_URL)), "judge")
        self.assertFalse(item["fixed"])
        self.assertEqual(item["permissions"], JUDGE_DEFAULT)

    def test_运动员角色默认权限且不固定(self):
        item = role_by_code(self.assertSuccess(self.client.get(ROLES_URL)), "athlete")
        self.assertFalse(item["fixed"])
        self.assertEqual(item["permissions"], ATHLETE_DEFAULT)

    def test_只有user_manage时也可访问(self):
        self.grant("athlete", "user.manage")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertSuccess(self.client.get(ROLES_URL))

    def test_只有role_manage时也可访问(self):
        self.grant("judge", "role.manage")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertSuccess(self.client.get(ROLES_URL))

    def test_两个权限都没有时返回403(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.client.get(ROLES_URL), 403, message="无权限访问")

    def test_未登录返回401(self):
        self.client.credentials()  # 清除凭据
        self.assertEnvelope(self.client.get(ROLES_URL), 401, message="请先登录")


class PermissionListTest(RbacApiTest):
    def test_管理员获取权限清单含12项及约定字段(self):
        data = self.assertSuccess(self.client.get(PERMISSIONS_URL))
        self.assertEqual(len(data), 12, "应列出全部 12 项权限")
        for item in data:
            code = item.get("code")
            self.assertEqual(set(item), PERMISSION_ITEM_KEYS, f"权限 {code} 的字段不符合约定")

    def test_权限清单按sort_order升序(self):
        data = self.assertSuccess(self.client.get(PERMISSIONS_URL))
        self.assertEqual([item["code"] for item in data], ALL_CODES, "清单顺序应与排序号一致")

    def test_没有role_manage时返回403(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.client.get(PERMISSIONS_URL), 403, message="无权限访问")

    def test_未登录返回401(self):
        self.client.credentials()  # 清除凭据
        self.assertEnvelope(self.client.get(PERMISSIONS_URL), 401, message="请先登录")


class RolePermissionUpdateTest(RbacApiTest):
    def test_设置角色权限返回更新后的角色(self):
        response = set_role_permissions(self.client, "judge", ["result.enter", "user.manage"])
        data = self.assertSuccess(response)
        self.assertEqual(data["code"], "judge")
        self.assertFalse(data["fixed"])
        self.assertEqual(
            data["permissions"], ["result.enter", "user.manage"], "响应应反映设置后的权限"
        )

    def test_设置结果写入角色权限表(self):
        set_role_permissions(self.client, "judge", ["result.enter", "user.manage"])
        held = held_codes(Role.objects.get(code="judge"))
        self.assertEqual(held, {"result.enter", "user.manage"})

    def test_未列出的权限被收回(self):
        set_role_permissions(self.client, "judge", ["user.manage"])
        held = held_codes(Role.objects.get(code="judge"))
        self.assertEqual(held, {"user.manage"}, "传全量权限，没有列出的即收回")

    def test_传空数组清空该角色全部权限(self):
        data = self.assertSuccess(set_role_permissions(self.client, "athlete", []))
        self.assertEqual(data["permissions"], [], "空数组表示清空")
        self.assertEqual(held_codes(Role.objects.get(code="athlete")), set())

    def test_重复的权限码只保留一条(self):
        body = ["result.enter", "user.manage", "user.manage"]
        set_role_permissions(self.client, "judge", body)
        count = RolePermission.objects.filter(role__code="judge").count()
        self.assertEqual(count, 2, "同一角色同一权限只应有一条记录")

    def test_管理员角色不可修改返回409(self):
        response = set_role_permissions(self.client, "admin", ["user.manage"])
        body = self.assertEnvelope(response, 409, message="管理员角色固定拥有全部权限，不能修改")
        self.assertEqual(
            body["data"],
            {"role": "admin", "reason": "管理员角色固定拥有全部权限，不能修改"},
            "409 的 data 应给出被拒的角色与原因",
        )

    def test_修改管理员被拒后管理员仍拥有全部权限(self):
        set_role_permissions(self.client, "admin", ["user.manage"])
        fresh = User.objects.get(pk=self.admin.pk)
        self.assertTrue(
            all(fresh.has_permission(code) for code in ALL_CODES), "管理员应仍有全部权限"
        )
        self.assertEqual(
            held_codes(Role.objects.get(code="admin")), set(ALL_CODES), "角色权限表不应被改动"
        )

    def test_未知权限码返回400且不改动原有权限(self):
        response = set_role_permissions(self.client, "judge", ["result.enter", "x.y"])
        body = self.assertFieldError(response, "permissions")
        self.assertIn("未知的权限", body["message"])
        self.assertEqual(held_codes(Role.objects.get(code="judge")), set(JUDGE_DEFAULT))

    def test_权限不是列表时返回400(self):
        response = self.client.put(role_permissions_url("judge"), {"permissions": "result.enter"})
        self.assertFieldError(response, "permissions")

    def test_角色不存在返回404(self):
        response = set_role_permissions(self.client, "nobody", [])
        self.assertEnvelope(response, 404)

    def test_没有role_manage时返回403(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        response = set_role_permissions(self.client, "judge", [])
        self.assertEnvelope(response, 403, message="无权限访问")
        held = held_codes(Role.objects.get(code="judge"))
        self.assertEqual(held, set(JUDGE_DEFAULT), "被拒绝的请求不应改动权限")

    def test_未登录返回401(self):
        self.client.credentials()  # 清除凭据
        response = set_role_permissions(self.client, "judge", [])
        self.assertEnvelope(response, 401, message="请先登录")


class PermissionChangeTakesEffectTest(RbacApiTest):
    """角色权限变了，该角色用户的下一次请求立即按新权限判断，不必重新登录"""

    def setUp(self):
        super().setUp()
        self.admin_client = APIClient()
        self.admin_client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def test_给裁判加上user_manage后同一token立即可访问users(self):
        token = bearer(self.judge)
        self.client.credentials(HTTP_AUTHORIZATION=token)
        self.assertEnvelope(self.client.get(USERS_URL), 403, message="无权限访问")
        set_role_permissions(self.admin_client, "judge", [*JUDGE_DEFAULT, "user.manage"])
        self.assertSuccess(self.client.get(USERS_URL))

    def test_收回后同一token立即恢复403(self):
        set_role_permissions(self.admin_client, "judge", [*JUDGE_DEFAULT, "user.manage"])
        token = bearer(self.judge)
        self.client.credentials(HTTP_AUTHORIZATION=token)
        self.assertSuccess(self.client.get(USERS_URL))
        set_role_permissions(self.admin_client, "judge", JUDGE_DEFAULT)
        self.assertEnvelope(self.client.get(USERS_URL), 403, message="无权限访问")

    def test_给运动员加上user_manage后可访问角色清单(self):
        token = bearer(self.athlete)
        self.client.credentials(HTTP_AUTHORIZATION=token)
        self.assertEnvelope(self.client.get(ROLES_URL), 403)
        set_role_permissions(self.admin_client, "athlete", [*ATHLETE_DEFAULT, "user.manage"])
        self.assertSuccess(self.client.get(ROLES_URL))

    def test_从裁判角色移除result_enter后auth_me的权限立即更新(self):
        token = bearer(self.judge)
        self.client.credentials(HTTP_AUTHORIZATION=token)
        me = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(me["permissions"], JUDGE_DEFAULT)
        set_role_permissions(self.admin_client, "judge", [])
        me = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(me["permissions"], [], "同一 token 不必重新登录就应看到新权限")
