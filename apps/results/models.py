"""数据模型：成绩表（产品方案 4.2.7）。

一条成绩记录对应「一名运动员在一场赛程中的一次比赛」。它在编排赛程时就建好了
（没有成绩、备注为正常），表示该运动员参加这场赛程，所以它也是赛程的参赛名单；
裁判录入成绩后，名次与得分由系统计算（规则 R-07、R-08）。
"""

from django.db import models

from apps.registrations.models import Registration
from apps.schedules.models import Schedule


class Result(models.Model):
    """一名运动员在一场赛程中的成绩"""

    class Remark(models.TextChoices):
        NORMAL = "正常", "正常"
        WITHDRAWN = "弃权", "弃权"
        FOUL = "犯规", "犯规"

    # 成绩：径赛以秒为单位，田赛以米为单位，计数类项目以次为单位；弃权、犯规或还没录入时为空
    score = models.DecimalField("成绩", max_digits=10, decimal_places=3, null=True, blank=True)
    rank = models.PositiveSmallIntegerField("名次", null=True, blank=True)
    points = models.PositiveSmallIntegerField("得分", default=0)

    schedule = models.ForeignKey(
        Schedule,
        on_delete=models.PROTECT,
        verbose_name="所属赛程",
        related_name="results",
    )
    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, verbose_name="对应的报名", related_name="results"
    )
    remark = models.CharField("备注", max_length=20, choices=Remark.choices, default=Remark.NORMAL)
    entered_at = models.DateTimeField("录入时间", null=True, blank=True)

    class Meta:
        db_table = "sports_result"
        ordering = ("pk",)
        verbose_name = "成绩"
        verbose_name_plural = "成绩"
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "registration"], name="unique_result_per_schedule"
            ),
        ]
        indexes = [models.Index(fields=["schedule"], name="result_schedule_idx")]

    def __str__(self):
        return f"{self.schedule}·{self.registration}"
