"""模型层（apps.accounts.models）：表名、唯一约束、种子数据、密码与角色 / 权限判断。"""

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from apps.accounts.models import Permission, Role, RolePermission, User
from apps.accounts.tests.helpers import (
    ALL_CODES,
    ATHLETE_DEFAULT,
    DEFAULT_PASSWORD,
    JUDGE_DEFAULT,
    held_codes,
    make_admin,
    make_athlete,
    make_judge,
)


class RoleModelTest(TestCase):
    def test_迁移后存在admin_judge_athlete三个角色(self):
        codes = set(Role.objects.values_list("code", flat=True))
        self.assertEqual(codes, {"admin", "judge", "athlete"}, "种子数据应带入三个角色")

    def test_角色名称与方案一致(self):
        names = dict(Role.objects.values_list("code", "name"))
        self.assertEqual(names, {"admin": "管理员", "judge": "裁判", "athlete": "运动员"})

    def test_表名为sports_role(self):
        self.assertEqual(Role._meta.db_table, "sports_role")

    def test_角色编码重复时被唯一约束拒绝(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Role.objects.create(code="admin", name="重复")

    def test_删除有用户的角色被PROTECT阻止(self):
        make_athlete("athlete01", student_no="20230001")
        with self.assertRaises(ProtectedError):
            Role.objects.get(code="athlete").delete()
        kept = User.objects.filter(username="athlete01").exists()
        self.assertTrue(kept, "被保护的角色与用户都应保留")

    def test_删除没有用户的角色可以成功(self):
        role = Role.objects.create(code="guest", name="观众")
        role.delete()
        self.assertFalse(Role.objects.filter(code="guest").exists())


class PermissionModelTest(TestCase):
    def test_迁移后存在12项权限且与编码清单一致(self):
        self.assertEqual(Permission.objects.count(), 12, "种子数据应带入 12 项权限")
        self.assertEqual(set(Permission.objects.values_list("code", flat=True)), set(ALL_CODES))

    def test_表名为sports_permission(self):
        self.assertEqual(Permission._meta.db_table, "sports_permission")

    def test_权限编码重复时被唯一约束拒绝(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Permission.objects.create(code="user.manage", name="重复", module="用户权限")

    def test_权限清单按sort_order升序(self):
        codes = list(Permission.objects.values_list("code", flat=True))
        self.assertEqual(
            codes, ALL_CODES, "种子的排序号与编码清单同序，查询结果应按 sort_order 排列"
        )


class RolePermissionModelTest(TestCase):
    def test_表名为sports_role_permission(self):
        self.assertEqual(RolePermission._meta.db_table, "sports_role_permission")

    def test_默认分配_管理员拥有全部权限(self):
        self.assertEqual(held_codes(Role.objects.get(code="admin")), set(ALL_CODES))

    def test_默认分配_裁判只有成绩录入(self):
        self.assertEqual(held_codes(Role.objects.get(code="judge")), set(JUDGE_DEFAULT))

    def test_默认分配_运动员有报名_我的赛程_我的成绩(self):
        self.assertEqual(held_codes(Role.objects.get(code="athlete")), set(ATHLETE_DEFAULT))

    def test_同一角色同一权限不重复(self):
        judge = Role.objects.get(code="judge")
        permission = Permission.objects.get(code="result.enter")  # 裁判默认已持有
        with self.assertRaises(IntegrityError), transaction.atomic():
            RolePermission.objects.create(role=judge, permission=permission)

    def test_删除角色时其权限关系一并删除(self):
        role = Role.objects.create(code="guest", name="观众")
        notice = Permission.objects.get(code="notice.manage")
        RolePermission.objects.create(role=role, permission=notice)
        role.delete()
        left = RolePermission.objects.filter(role_id=role.pk).exists()
        self.assertFalse(left, "外键应是 CASCADE")


class UserModelTest(TestCase):
    def test_表名为sports_user(self):
        self.assertEqual(User._meta.db_table, "sports_user")

    def test_新用户默认启用(self):
        self.assertTrue(make_athlete("athlete01").is_active)

    def test_禁用后is_active为False(self):
        user = make_athlete("athlete01", status=User.Status.DISABLED)
        self.assertFalse(user.is_active)

    def test_has_role_匹配任一角色编码返回True(self):
        self.assertTrue(make_judge("judge01").has_role("judge", "admin"))

    def test_has_role_角色不符返回False(self):
        user = make_judge("judge01")
        self.assertFalse(user.has_role("admin"), "裁判没有 admin 角色")
        self.assertFalse(user.has_role(), "不传编码时没有可匹配的角色")

    def test_set_password保存的是哈希且可用明文校验(self):
        user = User(username="judge01", role=Role.objects.get(code="judge"), real_name="甲")
        user.set_password(DEFAULT_PASSWORD)
        self.assertNotEqual(user.password, DEFAULT_PASSWORD, "不应保存明文")
        self.assertNotIn(DEFAULT_PASSWORD, user.password, "哈希里不应包含明文")
        self.assertTrue(user.check_password(DEFAULT_PASSWORD), "保存的哈希应能通过校验")

    def test_check_password_错误密码返回False(self):
        self.assertFalse(make_athlete("athlete01").check_password("Wrong123!"))

    def test_has_permission_管理员对全部权限恒为True(self):
        admin = make_admin("admin")
        for code in ALL_CODES:
            with self.subTest(code=code):
                self.assertTrue(admin.has_permission(code), "管理员角色固定拥有全部权限")

    def test_has_permission_其他角色按角色的权限判断(self):
        judge = make_judge("judge01")
        self.assertTrue(judge.has_permission("result.enter"))
        self.assertFalse(judge.has_permission("user.manage"), "裁判默认没有用户管理权限")

    def test_permission_codes_同一对象只计算一次并缓存(self):
        judge = make_judge("judge01")
        self.assertIs(judge.permission_codes(), judge.permission_codes(), "一次请求内应复用缓存")

    def test_角色的权限变化后重新读取用户即生效(self):
        judge = make_judge("judge01")
        self.assertEqual(judge.permission_codes(), set(JUDGE_DEFAULT))
        judge.role.permissions.add(Permission.objects.get(code="user.manage"))
        fresh = User.objects.get(pk=judge.pk)
        self.assertEqual(
            fresh.permission_codes(),
            set(JUDGE_DEFAULT) | {"user.manage"},
            "缓存只在对象上，下一次请求应读到新结果",
        )
