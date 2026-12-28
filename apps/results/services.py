"""成绩录入、自动排名、发布与撤回的业务规则（F-15 至 F-18，规则 R-07 至 R-10）。

裁判只能给自己被指派的、且已结束的赛程录成绩。录入分「保存」与「提交」：保存只是暂存，
成绩状态为「录入中」；提交时保存成绩并计算名次与得分，成绩状态置为「待发布」。
管理员确认后成绩才对外发布；已发布的成绩要更正，先由管理员撤回，裁判重新录入。
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.common.exceptions import BusinessError
from apps.results.models import Result
from apps.schedules.models import Schedule

NORMAL = Result.Remark.NORMAL
NOT_RANKED = (Result.Remark.WITHDRAWN, Result.Remark.FOUL)


class ResultService:
    # 规则 R-08：每个项目取前 8 名，依次记 9、7、6、5、4、3、2、1 分，其余记 0 分
    POINTS = (9, 7, 6, 5, 4, 3, 2, 1)

    @staticmethod
    def enter(actor, schedule_id, rows, submit):
        """录入一场赛程的成绩（F-15）。返回 (赛程, 全部成绩记录)。

        rows 是 [{registration_id, score, remark}]，没给出的运动员保持原样。
        submit 为真时提交并自动排名，否则只是保存。
        """
        with transaction.atomic():
            schedule = get_object_or_404(
                Schedule.objects.select_for_update().select_related("item__event"), pk=schedule_id
            )
            if schedule.judge_id != actor.pk:
                # 涉及具体数据的操作再校验归属：裁判只能录自己执裁的赛程（方案 3.4 节）
                raise PermissionDenied("只有本场赛程的录入裁判可以录入成绩")
            if schedule.status_at() != Schedule.Status.FINISHED:
                raise ResultService._conflict("比赛尚未结束，不能录入成绩", schedule)
            if schedule.result_status == Schedule.ResultStatus.PUBLISHED:
                raise ResultService._conflict("成绩已发布，需要更正时先由管理员撤回", schedule)

            results = {
                result.registration_id: result
                for result in schedule.results.select_related("registration__user")
            }
            updates = ResultService._validate(rows, results)
            now = timezone.now()
            for registration_id, score, remark in updates:
                result = results[registration_id]
                result.score = score
                result.remark = remark
                result.entered_at = now
                # 名次与得分只在提交时计算；保存后之前算过的作废
                result.rank = None
                result.points = 0
                result.save(update_fields=["score", "remark", "entered_at", "rank", "points"])

            if not submit:
                schedule.result_status = Schedule.ResultStatus.ENTERING
                schedule.save(update_fields=["result_status"])
                return schedule, list(results.values())

            ResultService._assert_rankable(results.values())
            ranked = ResultService.rank(schedule)
            schedule.result_status = Schedule.ResultStatus.PENDING
            schedule.save(update_fields=["result_status"])
            return schedule, ranked

    @staticmethod
    def rank(schedule):
        """按项目的排名规则计算一场赛程的名次与得分（规则 R-07、R-08），写回并返回全部成绩记录。

        只有「备注为正常且成绩非空」的记录参与排名：径赛（用时短者在前）按成绩升序，
        田赛（成绩大者在前）按成绩降序。成绩相同的名次并列，后面的名次顺延跳过
        （两人并列第 1，下一人是第 3 名），得分取并列中较高的那份。
        """
        rows = list(schedule.results.select_related("registration"))
        for row in rows:
            row.rank, row.points = None, 0
        valid = [row for row in rows if row.remark == NORMAL and row.score is not None]
        descending = schedule.item.rank_rule == schedule.item.RankRule.DESC
        valid.sort(
            key=lambda row: ((-row.score if descending else row.score), row.registration.reg_no)
        )
        position, previous = 0, None
        for index, row in enumerate(valid, start=1):
            if previous is None or row.score != previous:
                position, previous = index, row.score
            row.rank = position
            row.points = (
                ResultService.POINTS[position - 1] if position <= len(ResultService.POINTS) else 0
            )
        Result.objects.bulk_update(rows, ["rank", "points"])
        return rows

    @staticmethod
    def publish(schedule_id):
        """发布成绩（F-17，规则 R-09）：只有待发布的成绩才能发布"""
        with transaction.atomic():
            schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=schedule_id)
            if schedule.result_status != Schedule.ResultStatus.PENDING:
                raise ResultService._conflict("只有待发布的成绩才能发布", schedule)
            schedule.result_status = Schedule.ResultStatus.PUBLISHED
            schedule.save(update_fields=["result_status"])
            return schedule

    @staticmethod
    def revoke(schedule_id):
        """撤回成绩（F-17，规则 R-09）：只有已发布的成绩才能撤回。

        撤回后保留已录入的成绩供裁判修改，名次与得分清空，由裁判重新录入并提交。
        """
        with transaction.atomic():
            schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=schedule_id)
            if schedule.result_status != Schedule.ResultStatus.PUBLISHED:
                raise ResultService._conflict("只有已发布的成绩才能撤回", schedule)
            schedule.results.update(rank=None, points=0)
            schedule.result_status = Schedule.ResultStatus.REVOKED
            schedule.save(update_fields=["result_status"])
            return schedule

    @staticmethod
    def _validate(rows, results):
        """校验录入的每一行，返回 (registration_id, score, remark) 的列表"""
        seen, updates = set(), []
        for row in rows:
            registration_id = row["registration_id"]
            result = results.get(registration_id)
            if result is None:
                raise ValidationError(
                    {"results": [f"编号为 {registration_id} 的报名不在本场赛程的参赛名单里"]}
                )
            registration = result.registration
            if registration_id in seen:
                raise ValidationError(
                    {"results": [f"同一运动员出现了多次：报名编号 {registration.reg_no}"]}
                )
            seen.add(registration_id)
            if row["remark"] in NOT_RANKED and row["score"] is not None:
                raise ValidationError(
                    {"results": [f"弃权、犯规的运动员成绩须为空：{registration.user.real_name}"]}
                )
            updates.append((registration_id, row["score"], row["remark"]))
        return updates

    @staticmethod
    def _assert_rankable(results):
        """提交时至少要有一条有效成绩，否则没有可排名的内容"""
        if not any(row.remark == NORMAL and row.score is not None for row in results):
            raise ValidationError({"results": ["还没有录入任何成绩，不能提交"]})

    @staticmethod
    def _conflict(message, schedule):
        return BusinessError(message, {"schedule_id": schedule.pk, "reason": message})
