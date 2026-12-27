"""管理命令：按日期自动变更赛事状态（定时任务）。

规则在 EventService.auto_status：到了报名开始时间转「报名中」，过了报名截止时间转回「未开始」，
开赛转「进行中」，结束转「已结束」。本命令只负责对全部赛事执行一遍并输出结果，可以反复执行。

部署后由定时任务每小时调用一次：部署在虚拟机上时写进 crontab，部署在 k8s 上时用 CronJob。
    python manage.py update_event_status
"""

from django.core.management.base import BaseCommand

from apps.events.services import EventService


class Command(BaseCommand):
    help = "按日期自动变更赛事状态（报名中、进行中、未开始、已结束之间的自动变更）"

    def handle(self, *args, **options):
        changed = EventService.refresh_status()
        if not changed:
            self.stdout.write("没有需要变更状态的赛事")
            return
        for event, previous in changed:
            self.stdout.write(f"《{event.name}》：{previous} → {event.status}")
        self.stdout.write(self.style.SUCCESS(f"已变更 {len(changed)} 场赛事的状态"))
