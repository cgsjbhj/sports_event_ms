"""运动员报名应用的配置。"""

from django.apps import AppConfig


class RegistrationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.registrations"
    verbose_name = "运动员报名"
