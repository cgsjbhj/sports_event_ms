"""种子数据：12 项功能权限与各角色的默认权限。

默认分配与产品方案表 3-2 的角色访问矩阵一致：管理员全部，裁判只有成绩录入，
运动员有在线报名、我的赛程查询、个人成绩查询。迁移文件不 import 模型代码，
所以权限编码在这里写死一份，须与 apps.accounts.models.Permission.Codes 保持一致。
"""

from django.db import migrations

# （权限码，名称，所属模块，排序）
PERMISSIONS = [
    ("event.manage", "赛事与比赛项目维护", "赛事管理", 1),
    ("registration.submit", "在线报名与我的报名", "运动员报名", 2),
    ("registration.review", "报名审核", "运动员报名", 3),
    ("schedule.arrange", "赛程编排与发布", "赛程管理", 4),
    ("schedule.query_mine", "我的赛程查询", "赛程管理", 5),
    ("result.enter", "成绩录入", "成绩管理", 6),
    ("result.publish", "成绩确认发布与撤回", "成绩管理", 7),
    ("result.query_mine", "个人成绩查询", "成绩管理", 8),
    ("export.data", "数据导出", "数据导出", 9),
    ("user.manage", "用户账号管理", "用户权限", 10),
    ("role.manage", "角色权限设置", "用户权限", 11),
    ("notice.manage", "公告管理", "公告", 12),
]

DEFAULT_ROLE_PERMISSIONS = {
    "admin": [code for code, _, _, _ in PERMISSIONS],
    "judge": ["result.enter"],
    "athlete": ["registration.submit", "schedule.query_mine", "result.query_mine"],
}


def seed(apps, schema_editor):
    Permission = apps.get_model("accounts", "Permission")
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")

    permissions = {}
    for code, name, module, sort_order in PERMISSIONS:
        permissions[code], _ = Permission.objects.get_or_create(
            code=code, defaults={"name": name, "module": module, "sort_order": sort_order}
        )

    for role_code, codes in DEFAULT_ROLE_PERMISSIONS.items():
        role = Role.objects.filter(code=role_code).first()
        if role is None:
            continue
        held = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
        RolePermission.objects.bulk_create(
            RolePermission(role=role, permission=permissions[code])
            for code in codes
            if permissions[code].pk not in held
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_permission_alter_role_options_rolepermission_and_more"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
