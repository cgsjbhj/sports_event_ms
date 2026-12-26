"""数据模型：角色表、用户表、权限表与角色权限表。

角色表与用户表见产品方案 4.2.1、4.2.2。权限表与角色权限表是权限模型改为 RBAC 后新增的：
用户属于一个角色，角色拥有若干权限，角色的权限可以在后台配置。物理表名按方案加 sports_ 前缀，
主键为自增 BIGINT。本应用的用户模型即 AUTH_USER_MODEL；密码只保存 Django 生成的哈希值。
"""

from django.contrib.auth.hashers import check_password, make_password
from django.db import models

from apps.common.fields import TinyIntegerField


class Permission(models.Model):
    """功能权限：一项权限对应一组允许做的操作，接口与页面按权限码判断能否访问"""

    class Codes(models.TextChoices):
        EVENT_MANAGE = "event.manage", "赛事与比赛项目维护"
        REGISTRATION_SUBMIT = "registration.submit", "在线报名与我的报名"
        REGISTRATION_REVIEW = "registration.review", "报名审核"
        SCHEDULE_ARRANGE = "schedule.arrange", "赛程编排与发布"
        SCHEDULE_QUERY_MINE = "schedule.query_mine", "我的赛程查询"
        RESULT_ENTER = "result.enter", "成绩录入"
        RESULT_PUBLISH = "result.publish", "成绩确认发布与撤回"
        RESULT_QUERY_MINE = "result.query_mine", "个人成绩查询"
        EXPORT_DATA = "export.data", "数据导出"
        USER_MANAGE = "user.manage", "用户账号管理"
        ROLE_MANAGE = "role.manage", "角色权限设置"
        NOTICE_MANAGE = "notice.manage", "公告管理"

    code = models.CharField("权限编码", max_length=50, unique=True, choices=Codes.choices)
    name = models.CharField("权限名称", max_length=50)
    module = models.CharField("所属模块", max_length=20)
    sort_order = models.PositiveSmallIntegerField("排序", default=0)

    class Meta:
        db_table = "sports_permission"
        ordering = ("sort_order", "id")
        verbose_name = "权限"
        verbose_name_plural = "权限"

    def __str__(self):
        return self.name


class Role(models.Model):
    class Codes(models.TextChoices):
        ADMIN = "admin", "管理员"
        JUDGE = "judge", "裁判"
        ATHLETE = "athlete", "运动员"

    # 固定拥有全部权限、不可修改的角色
    FIXED_CODE = Codes.ADMIN

    code = models.CharField("角色编码", max_length=20, unique=True, choices=Codes.choices)
    name = models.CharField("角色名称", max_length=20)
    permissions = models.ManyToManyField(
        Permission, through="RolePermission", related_name="roles", verbose_name="权限"
    )

    class Meta:
        db_table = "sports_role"
        ordering = ("id",)
        verbose_name = "角色"
        verbose_name_plural = "角色"

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    """角色与权限的对应关系"""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, verbose_name="角色")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, verbose_name="权限")

    class Meta:
        db_table = "sports_role_permission"
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="unique_role_permission"),
        ]
        verbose_name = "角色权限"
        verbose_name_plural = "角色权限"


class User(models.Model):
    """用户。未登录的访问者（观众）不是账号，没有对应的记录"""

    class Status(models.IntegerChoices):
        DISABLED = 0, "禁用"
        ENABLED = 1, "启用"

    USERNAME_FIELD = "username"
    # 自定义用户模型必须声明；本项目用 create_admin 命令建账号，不走 createsuperuser
    REQUIRED_FIELDS = ["real_name"]

    username = models.CharField("用户名", max_length=50, unique=True)
    password = models.CharField("密码", max_length=128)
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, verbose_name="角色", related_name="users"
    )
    real_name = models.CharField("姓名", max_length=50)
    student_no = models.CharField("学号", max_length=20, null=True, blank=True)
    unit = models.CharField("单位", max_length=100, null=True, blank=True)
    phone = models.CharField("联系电话", max_length=20, null=True, blank=True)
    status = TinyIntegerField("状态", choices=Status.choices, default=Status.ENABLED)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "sports_user"
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def __str__(self):
        return self.username

    @property
    def is_active(self):
        """账号是否启用；禁用后不能登录，已颁发的 Token 也不再有效"""
        return self.status == self.Status.ENABLED

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def get_username(self):
        return self.username

    def set_password(self, raw_password):
        """保存密码的哈希值，不保存明文"""
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def has_role(self, *codes):
        """判断用户是否具有指定角色中的一个。角色决定进入哪套界面（前台或后台）"""
        return self.role.code in codes

    def permission_codes(self):
        """当前角色拥有的权限编码。管理员角色固定视为拥有全部权限。

        结果缓存在对象上，一次请求只查一次数据库；角色的权限被修改后，下一次请求就会读到新结果。
        """
        if not hasattr(self, "_permission_codes"):
            if self.role.code == Role.FIXED_CODE:
                self._permission_codes = set(Permission.Codes.values)
            else:
                self._permission_codes = set(self.role.permissions.values_list("code", flat=True))
        return self._permission_codes

    def has_permission(self, code):
        """RBAC 判断：用户 → 角色 → 权限"""
        return code in self.permission_codes()
