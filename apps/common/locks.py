"""MySQL 的命名锁。

用于「编号是全局流水、各请求又不共用行锁」的场合：取号前先拿一把命名锁，持有到事务结束，
并发的请求就串行取号，不会取到同一个号。命名锁不属于事务，须在同一个连接上释放，
所以 with 块要把事务整个包住：锁在事务提交或回滚之后才释放，下一个取号的请求
一定能看到这次写入的编号。
"""

from contextlib import contextmanager

from django.db import connection


@contextmanager
def named_lock(name, timeout=10, on_timeout=None):
    """取一把命名锁，退出 with 块时释放。

    on_timeout：等锁超过 timeout 秒时抛出的异常；不给时抛 RuntimeError。
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT GET_LOCK(%s, %s)", [name, timeout])
        acquired = cursor.fetchone()[0] == 1
    if not acquired:
        raise on_timeout if on_timeout is not None else RuntimeError(f"等不到命名锁：{name}")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("DO RELEASE_LOCK(%s)", [name])
