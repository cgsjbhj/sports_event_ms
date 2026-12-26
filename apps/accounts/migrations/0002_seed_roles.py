"""种子数据：三个角色（产品方案 4.2.1 节）。放在迁移里，新建的库与测试库都会带上。"""

from django.db import migrations

ROLES = (("admin", "管理员"), ("judge", "裁判"), ("athlete", "运动员"))


def seed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name in ROLES:
        Role.objects.get_or_create(code=code, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, migrations.RunPython.noop),
    ]
