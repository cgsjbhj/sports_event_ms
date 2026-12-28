"""并发编排：多个线程同时编排赛程，验证时间冲突检查在并发下成立。

冲突检查要先读已有的赛程再写入，两个请求各不修改对方的行，行锁拦不住，靠的是编排用的命名锁。
APITestCase 把每个用例包在一个事务里，别的数据库连接看不到它造的数据，所以这里用
TransactionTestCase。每个线程用自己的数据库连接，所有线程就绪后同时开始。
"""

import threading
from contextlib import contextmanager

from django.db import connections
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from apps.accounts.tests.helpers import bearer, make_admin, make_athlete, make_judge
from apps.events.tests.helpers import make_event, make_item, make_registration
from apps.registrations.models import Registration
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import SCHEDULES_URL, arrange_payload, at

READY_TIMEOUT = 30
JOIN_TIMEOUT = 180
VENUE_CONFLICT = "同一场地同一时间已有赛程"
JUDGE_CONFLICT = "该裁判同一时间已有执裁的赛程"


def status_codes(responses):
    return sorted(response.status_code for response in responses)


def reasons(responses):
    """各响应里 409 的原因（去掉后面写明的赛程编号），成功的响应不计入"""
    return {
        response.json()["data"]["reason"].split("「")[0]
        for response in responses
        if response.status_code == 409
    }


class ArrangeConcurrencyTest(TransactionTestCase):
    """数据集：管理员 1 人、裁判 2 人；8 场比赛日期相同的赛事各设 1 个项目，
    每个项目有 1 条已通过的报名
    """

    # 用例结束时清空数据表，并恢复迁移种下的角色与权限。available_apps 写的是应用的 name
    serialized_rollback = True
    available_apps = [
        "apps.accounts",
        "apps.events",
        "apps.registrations",
        "apps.schedules",
        "apps.results",
    ]

    def setUp(self):
        self.admin = make_admin("admin")
        self.judge = make_judge("judge01")
        self.judge2 = make_judge("judge02")
        self.event = make_event(
            "运动会", start=10, end=11, status="报名中", reg_start=-48, reg_deadline=48
        )
        self.items = []
        for index in range(1, 9):
            # 每个线程编排不同赛事的项目。同一场赛事的编排本来就会串行：编排事务的第一条语句是
            # 带关联查询的加锁读，赛事行也被锁上。那样测不到命名锁。命名锁要防的是跨赛事的冲突：
            # 两场赛事在同一场地同一时间，或同一名裁判同时被指派给两场赛事
            event = (
                self.event
                if index == 1
                else make_event(
                    f"运动会 {index}",
                    start=10,
                    end=11,
                    status="报名中",
                    reg_start=-48,
                    reg_deadline=48,
                )
            )
            item = make_item(event, f"第 {index} 项")
            athlete = make_athlete(f"player{index:02d}", student_no=f"2030{index:04d}")
            make_registration(
                athlete, item, status=Registration.Status.APPROVED, reviewer=self.admin
            )
            self.items.append(item)

    def run_in_threads(self, workers):
        """每个 worker 在独立线程、独立数据库连接里执行。

        返回各自的结果，线程里的异常在主线程重新抛出。
        """
        ready = threading.Barrier(len(workers))
        results = [None] * len(workers)

        def run(index, worker):
            try:
                ready.wait(timeout=READY_TIMEOUT)
                results[index] = worker()
            except Exception as error:
                results[index] = error
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=run, args=(index, worker))
            for index, worker in enumerate(workers)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=JOIN_TIMEOUT)
        for result in results:
            if result is None:
                self.fail(f"有线程在 {JOIN_TIMEOUT} 秒内没有结束")
            if isinstance(result, Exception):
                raise result
        return results

    def arrange_as(self, item, judge, **overrides):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        return client.post(SCHEDULES_URL, arrange_payload(item, judge, at(10), **overrides))

    @contextmanager
    def rendezvous_before_insert(self, parties, timeout=2):
        """让各线程都走到「冲突检查已过、还没写入赛程」的时刻再一起放行。

        只靠线程同时起跑并不能保证竞争：各线程建立数据库连接有先有后，第一个往往已经提交，
        其余的才去检查。所以给写入赛程这一步挂一个闸门（用完删掉），把竞争逼出来。
        没有锁时，所有线程都会停在闸门前等齐，然后同时写入。有锁时线程本就串行：
        第一个线程等不到别人，超时后自己继续；其余线程拿到锁后闸门已破，直接通过。
        """
        gate = threading.Barrier(parties, timeout=timeout)
        create_schedule = Schedule.objects.create

        def paused_create(*args, **kwargs):
            try:
                gate.wait()
            except threading.BrokenBarrierError:
                pass
            return create_schedule(*args, **kwargs)

        Schedule.objects.create = paused_create
        try:
            yield
        finally:
            del Schedule.objects.create

    def test_同时编排同一场地同一时间只有一场成功(self):
        with self.rendezvous_before_insert(8):
            responses = self.run_in_threads(
                [
                    lambda item=item: self.arrange_as(item, self.judge2, venue="径赛跑道")
                    for item in self.items[:8]
                ]
            )
        self.assertEqual(status_codes(responses), [201] + [409] * 7)
        self.assertEqual(reasons(responses), {VENUE_CONFLICT})
        self.assertEqual(Schedule.objects.count(), 1)
        # 被拒的 7 个项目没有留下参赛名单
        self.assertEqual(Schedule.objects.get().results.count(), 1)

    def test_同一裁判同一时间只能执裁一场(self):
        with self.rendezvous_before_insert(8):
            responses = self.run_in_threads(
                [
                    lambda item=item, index=index: self.arrange_as(
                        item, self.judge, venue=f"场地 {index}"
                    )
                    for index, item in enumerate(self.items[:8], start=1)
                ]
            )
        self.assertEqual(status_codes(responses), [201] + [409] * 7)
        self.assertEqual(reasons(responses), {JUDGE_CONFLICT})
        self.assertEqual(Schedule.objects.count(), 1)

    def test_互不冲突的赛程同时编排都成功且编号不重复(self):
        # 每场用不同的场地和不同的开始时间，裁判在两人之间交替，谁也不与谁冲突
        responses = self.run_in_threads(
            [
                lambda item=item, index=index: self.arrange_as(
                    item,
                    self.judge if index % 2 else self.judge2,
                    start_time=at(10, 8 + index).isoformat(),
                    venue=f"场地 {index}",
                )
                for index, item in enumerate(self.items[:8], start=1)
            ]
        )
        self.assertEqual(status_codes(responses), [201] * 8)
        numbers = sorted(Schedule.objects.values_list("schedule_no", flat=True))
        self.assertEqual(len(numbers), len(set(numbers)), "赛程编号不应重复")
        self.assertEqual(
            [number[-3:] for number in numbers], [f"{number:03d}" for number in range(1, 9)]
        )
