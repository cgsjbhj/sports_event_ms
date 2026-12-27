"""并发提交：多个线程同时提交报名，验证赛事行上的锁确实起作用。

APITestCase 把每个用例包在一个事务里，别的数据库连接看不到它造的数据，所以这里用
TransactionTestCase（用例之间清空数据表，再恢复迁移种下的角色与权限）。每个线程用自己的
数据库连接，提交走真实的 HTTP 请求路径；所有线程就绪后同时开始。
"""

import threading

from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.helpers import bearer, make_admin, make_athlete
from apps.events.models import Event
from apps.events.tests.helpers import (
    detail_url,
    item_payload,
    item_url,
    make_item,
    make_open_event,
    make_registration,
)
from apps.registrations.models import Registration
from apps.registrations.tests.helpers import REGISTRATIONS_URL, submit_payload

READY_TIMEOUT = 30
JOIN_TIMEOUT = 180
FULL_MESSAGE = "项目已满员"
LIMIT_MESSAGE = f"同一赛事每人最多报 {Registration.MAX_ITEMS_PER_EVENT} 个项目"
DUPLICATE_MESSAGE = "已报名该项目，不能重复报名"


def status_codes(responses):
    return sorted(response.status_code for response in responses)


def reasons(responses):
    """各响应里 409 的原因，成功的响应不计入"""
    return {
        response.json()["data"]["reason"] for response in responses if response.status_code == 409
    }


class RegistrationConcurrencyTest(TransactionTestCase):
    """数据集：管理员 1 人、运动员 12 人，一场正在报名的赛事"""

    # 用例结束时清空数据表，并恢复迁移种下的角色与权限。available_apps 写的是应用的 name，不是 label
    serialized_rollback = True
    available_apps = ["apps.accounts", "apps.events", "apps.registrations"]

    def setUp(self):
        self.admin = make_admin("admin")
        self.athletes = [
            make_athlete(f"athlete{i:02d}", student_no=f"2023{i:04d}") for i in range(1, 13)
        ]
        self.event = make_open_event("2026 年校秋季田径运动会")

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

    def submit_as(self, user, item):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=bearer(user))
        return client.post(REGISTRATIONS_URL, submit_payload([item]))

    def delete_event_as_admin(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        return client.delete(detail_url(self.event))

    def test_多人同时抢最后一个名额只有一人成功(self):
        item = make_item(self.event, "男子 100 米", max_entries=1)
        responses = self.run_in_threads(
            [lambda athlete=athlete: self.submit_as(athlete, item) for athlete in self.athletes[:8]]
        )
        self.assertEqual(status_codes(responses), [201] + [409] * 7)
        self.assertEqual(reasons(responses), {FULL_MESSAGE})
        self.assertEqual(item.registrations.count(), 1)

    def test_多人同时报名时不会超过限报人数(self):
        item = make_item(self.event, "男子 100 米", max_entries=3)
        responses = self.run_in_threads(
            [lambda athlete=athlete: self.submit_as(athlete, item) for athlete in self.athletes]
        )
        self.assertEqual(status_codes(responses), [201] * 3 + [409] * 9)
        self.assertEqual(reasons(responses), {FULL_MESSAGE})
        self.assertEqual(item.registrations.count(), 3)

    def test_同一人同时报不同项目时不超过限报项数(self):
        athlete = self.athletes[0]
        items = [make_item(self.event, f"第 {number} 项") for number in range(1, 7)]
        responses = self.run_in_threads(
            [lambda item=item: self.submit_as(athlete, item) for item in items]
        )
        self.assertEqual(status_codes(responses), [201] * 2 + [409] * 4)
        self.assertEqual(reasons(responses), {LIMIT_MESSAGE})
        self.assertEqual(Registration.objects.filter(user=athlete).count(), 2)

    def test_同一人同时重复报同一项目只有一条记录(self):
        athlete = self.athletes[0]
        item = make_item(self.event, "男子 100 米", max_entries=100)
        responses = self.run_in_threads([lambda: self.submit_as(athlete, item) for _ in range(6)])
        self.assertEqual(status_codes(responses), [201] + [409] * 5)
        self.assertEqual(reasons(responses), {DUPLICATE_MESSAGE})
        self.assertEqual(item.registrations.count(), 1)

    def test_不同赛事同时提交时报名编号不重复(self):
        events = [make_open_event(f"第 {number} 场赛事") for number in range(1, 9)]
        items = [make_item(event, "男子 100 米") for event in events]
        pairs = list(zip(self.athletes, items, strict=False))
        responses = self.run_in_threads(
            [
                lambda athlete=athlete, item=item: self.submit_as(athlete, item)
                for athlete, item in pairs
            ]
        )
        self.assertEqual(status_codes(responses), [201] * 8)
        prefix = f"BM{timezone.localdate():%Y%m%d}"
        numbers = sorted(Registration.objects.values_list("reg_no", flat=True))
        self.assertEqual(numbers, [f"{prefix}{number:03d}" for number in range(1, 9)])

    def test_提交失败时取号锁也被释放(self):
        """取号锁在事务结束（哪怕是回滚）之后才释放。一个连接提交失败后，另一个连接必须还能马上提交：
        锁要是滞留在失败的连接上，后面的提交会一直等到超时。"""
        full = make_item(self.event, "男子 100 米", max_entries=1)
        make_registration(self.athletes[0], full)
        other = make_item(make_open_event("另一场赛事"), "男子 5 公里")
        failed = threading.Event()
        keep_connection = threading.Event()

        def failing_submit():
            response = self.submit_as(self.athletes[1], full)
            failed.set()
            # 先不关连接：锁如果没释放，就还留在这个连接上
            keep_connection.wait(timeout=READY_TIMEOUT)
            return response

        def submit_after_failure():
            failed.wait(timeout=READY_TIMEOUT)
            response = self.submit_as(self.athletes[2], other)
            keep_connection.set()
            return response

        first, second = self.run_in_threads([failing_submit, submit_after_failure])
        self.assertEqual(first.status_code, 409)
        self.assertEqual(second.status_code, 201, "前一个连接提交失败后不应占着取号锁")

    def test_调低限报人数与提交报名同时进行时不会超员(self):
        """提交走到「校验已过、还没写库」时停住，这时管理员把限报人数调到已报人数。

        管理员的修改要等提交结束，再按最新的已报人数判断，所以被拒绝；
        不会出现限报已调低、报名却写进去的超员结果。
        """
        item = make_item(self.event, "男子 100 米", max_entries=3)
        for athlete in self.athletes[:2]:
            make_registration(athlete, item)
        validated = threading.Event()
        proceed = threading.Event()
        create_registration = Registration.objects.create

        def paused_create(*args, **kwargs):
            validated.set()
            proceed.wait(timeout=READY_TIMEOUT)
            return create_registration(*args, **kwargs)

        def submit_then_pause():
            return self.submit_as(self.athletes[2], item)

        def lower_limit_after_validation():
            validated.wait(timeout=READY_TIMEOUT)
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
            response = client.put(item_url(item), item_payload(max_entries=2))
            proceed.set()
            return response

        # 只在提交线程写库前停一下：给管理器的实例挂一个替身，用完删掉
        Registration.objects.create = paused_create
        try:
            submit_response, admin_response = self.run_in_threads(
                [submit_then_pause, lower_limit_after_validation]
            )
        finally:
            del Registration.objects.create

        self.assertEqual(submit_response.status_code, 201)
        self.assertEqual(admin_response.status_code, 409)
        self.assertEqual(admin_response.json()["message"], "限报人数不能小于已报人数（3）")
        item.refresh_from_db()
        self.assertEqual(item.max_entries, 3, "被拒绝的修改不应生效")

    def test_删除赛事与提交报名同时进行时不会出错(self):
        """谁先拿到锁看时机，但两种结果都说得通：删除成功时赛事与项目一并消失、没有留下报名；
        删除被拒绝时赛事还在，并且名下确实有报名"""
        item = make_item(self.event, "男子 100 米", max_entries=100)
        workers = [
            lambda athlete=athlete: self.submit_as(athlete, item) for athlete in self.athletes[:6]
        ]
        workers.append(self.delete_event_as_admin)
        responses = self.run_in_threads(workers)
        codes = [response.status_code for response in responses]
        self.assertTrue(
            set(codes) <= {200, 201, 400, 409}, f"不应出现服务器错误，实际的状态码：{codes}"
        )
        delete = responses[-1]
        registrations = Registration.objects.count()
        if delete.status_code == 200:
            self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())
            self.assertEqual(registrations, 0, "赛事删掉后不应留下报名")
        else:
            self.assertEqual(delete.status_code, 409)
            self.assertEqual(delete.json()["message"], "该赛事已有报名，不能删除")
            self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
            self.assertGreater(registrations, 0)
