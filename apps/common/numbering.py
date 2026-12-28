"""业务编号的生成：前缀 + 日期（8 位）+ 当日流水号（不足补零），如 BM20261103021、KC20261114018。

流水号在同一天内连续，所有赛事共用。调用方须先持有当天的命名锁并处在事务里，
否则并发取号会拿到同一个号。
"""

# 流水号至少的位数，超过后位数自然增长
DEFAULT_DIGITS = 3


def daily_prefix(prefix, day):
    """编号的前缀部分：字母前缀加日期，如 BM20261103"""
    return f"{prefix}{day:%Y%m%d}"


def next_numbers(queryset, field, prefix, count, digits=DEFAULT_DIGITS):
    """接着 prefix 当天已有的最大流水号，返回 count 个连续的编号

    queryset 是编号所在模型的查询集，field 是编号字段名。
    """
    taken = queryset.filter(**{f"{field}__startswith": prefix}).values_list(field, flat=True)
    last = max(
        (int(number[len(prefix) :]) for number in taken if number[len(prefix) :].isdigit()),
        default=0,
    )
    return [f"{prefix}{number:0{digits}d}" for number in range(last + 1, last + count + 1)]
