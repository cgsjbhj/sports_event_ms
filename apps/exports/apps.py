"""数据导出应用的配置。本应用没有数据表，只把各模块的数据写成 Excel 文件。"""

from django.apps import AppConfig


class ExportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.exports"
    verbose_name = "数据导出"
