"""赛程编排、发布与查询的业务规则（F-12 至 F-14，规则 R-05、R-06、R-10）。

编排一场赛程时确定参赛名单（自动分配，见 candidates）、检查时间冲突（规则 R-06）、
生成赛程编号，并为每名参赛的运动员建一条空的成绩记录，作为这场赛程的参赛名单。

时间冲突的检查要看到别的请求刚编排的赛程，而两个请求各不修改对方的行，行锁拦不住；
赛程编号又是当日流水，各赛事共用。同一场赛事的编排会被赛事行上的锁串行，但跨赛事的冲突
（两场赛事用同一场地或同一名裁判）和取号没有任何共用的行。所以编排、修改、删除赛程
统一先取一把全局的命名锁，彼此串行执行。
"""

from collections import Counter, defaultdict
from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role, User
from apps.common.exceptions import BusinessError
from apps.common.locks import named_lock
from apps.common.numbering import daily_prefix, next_numbers
from apps.events.models import EventItem
from apps.registrations.models import Registration
from apps.results.models import Result
from apps.schedules.models import Schedule

PRELIM = Schedule.Round.PRELIM
FINAL = Schedule.Round.FINAL
# 成绩已提交给管理员的状态
SUBMITTED = (Schedule.ResultStatus.PENDING, Schedule.ResultStatus.PUBLISHED)


class ScheduleService:
    # 赛程编号 = 前缀 + 比赛日期（8 位）+ 当日流水号，如 KC20261114018
    SCHEDULE_NO_PREFIX = "KC"
    # 等编排锁的最长秒数；超时说明前一个编排请求卡住了，不是正常的排队
    LOCK_TIMEOUT = 10
    # 编排、修改、删除赛程共用的全局命名锁
    ARRANGE_LOCK = "schedule:arrange"
    # 决赛默认取预赛成绩靠前的 8 人
    DEFAULT_FINALISTS = 8

    # ---- 编排与维护 ----

    @classmethod
    def arrange(
        cls,
        item_id,
        *,
        round,
        start_time,
        duration_minutes,
        venue,
        judge_id,
        capacity=None,
    ):
        """编排一场赛程（F-12）。返回带参赛名单的赛程。

        capacity 是本场人数，缺省时预赛取全部候选；决赛在有预赛时取预赛成绩靠前的 8 人，
        没有预赛时取全部候选。
        """
        with cls._arrange_lock():
            with transaction.atomic():
                # 事务里第一条语句是带关联查询的加锁读：项目行连同所属赛事行一起锁上，
                # 同一场赛事的编排因此串行；之后的读取不会落在等锁之前的快照上
                item = get_object_or_404(
                    EventItem.objects.select_for_update().select_related("event"), pk=item_id
                )
                cls._check_time(item, start_time)
                judge = cls._judge(judge_id)
                if round == FINAL and cls._has_final(item):
                    raise cls._conflict("该项目的决赛已经编排过，不能重复编排")

                candidates = cls.candidates(item, round)
                wanted = capacity if capacity is not None else cls._default_capacity(item, round)
                cls._check_candidates(item, round, candidates, wanted)

                cls._assert_no_conflict(
                    venue, judge, start_time, start_time + timedelta(minutes=duration_minutes)
                )

                heat_no = 0
                if round == PRELIM:
                    heat_no = Schedule.objects.filter(item=item, round=PRELIM).count() + 1
                [schedule_no] = next_numbers(
                    Schedule.objects,
                    "schedule_no",
                    daily_prefix(cls.SCHEDULE_NO_PREFIX, timezone.localdate(start_time)),
                    1,
                )
                schedule = Schedule.objects.create(
                    schedule_no=schedule_no,
                    item=item,
                    round=round,
                    heat_no=heat_no,
                    start_time=start_time,
                    venue=venue,
                    judge=judge,
                    duration_minutes=duration_minutes,
                )
                # 参赛名单：每名运动员一条空的成绩记录，裁判在其上录入成绩
                Result.objects.bulk_create(
                    Result(schedule=schedule, registration=registration)
                    for registration in candidates[:wanted]
                )
                return (
                    Schedule.objects.with_counts()
                    .select_related("item__event", "judge")
                    .prefetch_related("results__registration__user")
                    .get(pk=schedule.pk)
                )

    @classmethod
    def update(cls, schedule_id, *, start_time, duration_minutes, venue, judge_id):
        """修改赛程的开始时间、预计时长、场地与录入裁判。已录入成绩的赛程不能修改"""
        with cls._arrange_lock():
            with transaction.atomic():
                schedule = get_object_or_404(
                    Schedule.objects.select_for_update().select_related("item__event"),
                    pk=schedule_id,
                )
                cls._assert_editable(schedule)
                cls._check_time(schedule.item, start_time)
                judge = cls._judge(judge_id)
                cls._assert_no_conflict(
                    venue,
                    judge,
                    start_time,
                    start_time + timedelta(minutes=duration_minutes),
                    exclude=schedule.pk,
                )
                schedule.start_time = start_time
                schedule.duration_minutes = duration_minutes
                schedule.venue = venue
                schedule.judge = judge
                schedule.save(update_fields=["start_time", "duration_minutes", "venue", "judge"])
                return schedule

    @classmethod
    def delete(cls, schedule_id):
        """删除赛程：已录入成绩的赛程不能删除（方案 6.2 节）。连同它的参赛名单一起删除"""
        with cls._arrange_lock():
            with transaction.atomic():
                schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=schedule_id)
                cls._assert_editable(schedule, verb="不能删除")
                schedule.results.all().delete()
                schedule.delete()

    @staticmethod
    def publish(schedule_id):
        """发布赛程（F-13）：发布后运动员、裁判与观众才能查到。重复发布没有影响"""
        with transaction.atomic():
            schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=schedule_id)
            if schedule.published != 1:
                schedule.published = 1
                schedule.save(update_fields=["published"])
            return schedule

    @staticmethod
    def finish(schedule_id):
        """把赛程置为「已结束」，比赛提前结束时用。已经结束的保持不变"""
        with transaction.atomic():
            schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=schedule_id)
            if schedule.status != Schedule.Status.FINISHED:
                schedule.status = Schedule.Status.FINISHED
                schedule.save(update_fields=["status"])
            return schedule

    # ---- 参赛名单 ----

    @staticmethod
    def candidates(item, round):
        """某项目某轮次的候选名单，按优先顺序排列（规则 R-05：只对审核通过的报名编排）。

        预赛：该项目已通过、还没排进预赛的报名，按报名编号排序。
        决赛：项目没有预赛时，取已通过、还没排进决赛的报名；有预赛时，取预赛成绩靠前的运动员
        ——各组合在一起按项目的排名规则排序，只算已提交给管理员的成绩，弃权、犯规与未录成绩的不算。
        「排进某轮次」以在该轮次的赛程里有成绩记录为准。
        """
        approved = (
            Registration.objects.filter(item=item, status=Registration.Status.APPROVED)
            .select_related("user")
            .order_by("reg_no")
        )
        if round == PRELIM:
            in_prelim = Result.objects.filter(schedule__item=item, schedule__round=PRELIM)
            return list(approved.exclude(pk__in=in_prelim.values_list("registration_id")))

        in_final = Result.objects.filter(schedule__item=item, schedule__round=FINAL)
        if not Schedule.objects.filter(item=item, round=PRELIM).exists():
            return list(approved.exclude(pk__in=in_final.values_list("registration_id")))
        scored = (
            Result.objects.filter(
                schedule__item=item, schedule__round=PRELIM, remark=Result.Remark.NORMAL
            )
            .filter(schedule__result_status__in=SUBMITTED)
            .exclude(score=None)
            .exclude(registration_id__in=in_final.values_list("registration_id"))
        )
        order = "-score" if item.rank_rule == EventItem.RankRule.DESC else "score"
        return [
            result.registration
            for result in scored.select_related("registration__user").order_by(
                order, "registration__reg_no"
            )
        ]

    @staticmethod
    def _default_capacity(item, round):
        """本场人数的缺省值"""
        if round == FINAL and Schedule.objects.filter(item=item, round=PRELIM).exists():
            return ScheduleService.DEFAULT_FINALISTS
        return None

    @staticmethod
    def progress_of(items):
        """若干个比赛项目的编排进度 {项目编号: 进度}，供后台「待编排项目」队列使用。

        每个项目的进度：
          approved_count         审核通过的报名人数
          prelim_heat_count      已编排的预赛组数
          prelim_pending_count   还没排进预赛的已通过报名人数
          prelim_submitted       预赛成绩是否已提交；项目没有预赛时为 True
          final_candidate_count  可编排进决赛的人数；预赛成绩还没提交时为 None（此时不能编排决赛）
          final_arranged         是否已编排了决赛

        口径与 candidates 一致：只对审核通过的报名编排；项目有预赛时，决赛候选是已提交的预赛成绩里
        备注为正常、成绩非空的，已排进决赛的不再算。不论多少个项目，都只查 5 次数据库。
        """
        items = list(items)
        approved = defaultdict(set)
        for item_id, registration_id in Registration.objects.filter(
            item__in=items, status=Registration.Status.APPROVED
        ).values_list("item_id", "pk"):
            approved[item_id].add(registration_id)

        prelim_heats, final_arranged, prelim_submitted = Counter(), set(), set()
        for schedule in Schedule.objects.filter(item__in=items):
            if schedule.round == PRELIM:
                prelim_heats[schedule.item_id] += 1
                if schedule.result_status in SUBMITTED:
                    prelim_submitted.add(schedule.item_id)
            else:
                final_arranged.add(schedule.item_id)

        def placed(round):
            """{项目编号: 排进该轮次赛程的报名编号}"""
            placed = defaultdict(set)
            rows = Result.objects.filter(
                schedule__item__in=items, schedule__round=round
            ).values_list("schedule__item_id", "registration_id")
            for item_id, registration_id in rows:
                placed[item_id].add(registration_id)
            return placed

        in_prelim, in_final = placed(PRELIM), placed(FINAL)
        # 已提交的预赛成绩里备注为正常、成绩非空的
        finalists = defaultdict(set)
        scored = (
            Result.objects.filter(
                schedule__item__in=items, schedule__round=PRELIM, remark=Result.Remark.NORMAL
            )
            .filter(schedule__result_status__in=SUBMITTED)
            .exclude(score=None)
            .values_list("schedule__item_id", "registration_id")
        )
        for item_id, registration_id in scored:
            finalists[item_id].add(registration_id)

        progress = {}
        for item in items:
            has_prelim = prelim_heats[item.pk] > 0
            submitted = not has_prelim or item.pk in prelim_submitted
            # 没有预赛的项目，决赛候选是全部已通过的报名
            pool = finalists[item.pk] if has_prelim else approved[item.pk]
            progress[item.pk] = {
                "approved_count": len(approved[item.pk]),
                "prelim_heat_count": prelim_heats[item.pk],
                "prelim_pending_count": len(approved[item.pk] - in_prelim[item.pk]),
                "prelim_submitted": submitted,
                "final_candidate_count": len(pool - in_final[item.pk]) if submitted else None,
                "final_arranged": item.pk in final_arranged,
            }
        return progress

    # ---- 校验 ----

    @classmethod
    def _check_candidates(cls, item, round, candidates, wanted):
        """本场人数至少为 1；没有可编排的运动员时说明原因"""
        if wanted is not None and wanted < 1:
            raise ValidationError({"capacity": ["本场人数至少为 1"]})
        if candidates:
            return
        has_final = cls._has_final(item)
        if round == FINAL and Schedule.objects.filter(item=item, round=PRELIM).exists():
            if (
                not Result.objects.filter(schedule__item=item, schedule__round=PRELIM)
                .filter(schedule__result_status__in=SUBMITTED)
                .exists()
            ):
                raise cls._conflict("预赛成绩还没有提交，暂不能编排决赛")
            if has_final:
                raise cls._conflict("该项目的决赛已经编排过，不能重复编排")
            raise cls._conflict("预赛成绩里没有有效成绩，没有可编排进决赛的运动员")
        if has_final:
            raise cls._conflict("该项目的决赛已经编排过，不能重复编排")
        if not Registration.objects.filter(item=item, status=Registration.Status.APPROVED).exists():
            raise cls._conflict("该项目还没有审核通过的报名，不能编排")
        raise cls._conflict("该项目审核通过的报名都已编排")

    @staticmethod
    def _has_final(item):
        return Schedule.objects.filter(item=item, round=FINAL).exists()

    @staticmethod
    def _check_time(item, start_time):
        """比赛时间须落在赛事的比赛日期之内"""
        day = timezone.localtime(start_time).date()
        if day < item.event.start_date or day > item.event.end_date:
            raise ValidationError({"start_time": ["比赛时间须在赛事的比赛日期之内"]})

    @staticmethod
    def _judge(judge_id):
        """录入裁判须是启用状态的裁判账号"""
        judge = User.objects.filter(pk=judge_id).select_related("role").first()
        if (
            judge is None
            or judge.role.code != Role.Codes.JUDGE
            or judge.status != User.Status.ENABLED
        ):
            raise ValidationError({"judge": ["录入裁判须是启用状态的裁判账号"]})
        return judge

    @staticmethod
    def _assert_editable(schedule, verb="不能修改"):
        """已录入成绩的赛程不能修改或删除：要改先由管理员撤回成绩"""
        entered = schedule.results.exclude(entered_at=None).exists()
        if entered or schedule.result_status != Schedule.ResultStatus.NONE:
            raise ScheduleService._conflict(
                f"该赛程已录入成绩，{verb}。需要更正时先由管理员撤回成绩",
                schedule_id=schedule.pk,
            )

    @staticmethod
    def _assert_no_conflict(venue, judge, start, end, exclude=None):
        """规则 R-06：同一场地的比赛时间不得重叠，同一裁判同一时间不得执裁两场。

        先按开始时间粗筛出可能相交的赛程，再逐场比较时间段 [开始, 开始 + 预计时长)。
        """
        others = Schedule.objects.select_for_update().filter(
            start_time__lt=end,
            start_time__gt=start - timedelta(minutes=Schedule.MAX_DURATION),
        )
        if exclude is not None:
            others = others.exclude(pk=exclude)
        for other in others:
            if other.end_time <= start:
                continue
            if other.venue == venue:
                raise ScheduleService._conflict(
                    f"同一场地同一时间已有赛程「{other.schedule_no}」", schedule_id=other.pk
                )
            if judge is not None and other.judge_id == judge.pk:
                raise ScheduleService._conflict(
                    f"该裁判同一时间已有执裁的赛程「{other.schedule_no}」", schedule_id=other.pk
                )

    @classmethod
    def _arrange_lock(cls):
        return named_lock(
            cls.ARRANGE_LOCK,
            cls.LOCK_TIMEOUT,
            on_timeout=BusinessError("正在编排其他赛程，请稍后重试", code=503, status_code=503),
        )

    @staticmethod
    def _conflict(message, **data):
        return BusinessError(message, {**data, "reason": message})
