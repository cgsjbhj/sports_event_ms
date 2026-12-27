"""按产品方案 6.2 节裁剪方法的路由器。

接口路径不带末尾斜杠。SimpleRouter 默认给 /资源/{id} 配了 GET、PUT、PATCH、DELETE，
而方案往往只定义其中一部分；多配的方法落到视图集里没有的方法上，访问时会返回 500。
用这里生成的路由器时，详情路由只保留方案定义的方法，访问其余方法返回 405。
"""

from rest_framework.routers import SimpleRouter

# GET /资源、POST /资源 两个集合路由在 router.routes 里固定是前两项，第三项起是详情路由
_DETAIL_ROUTE_INDEX = 2


def build_router(detail_methods):
    """生成路径不带末尾斜杠的 SimpleRouter，并把详情路由的方法限定为 detail_methods。

    detail_methods 形如 {"get": "retrieve", "put": "update", "delete": "destroy"}，
    键是 HTTP 方法，值是视图集里的方法名。传空字典时去掉详情路由，/资源/{id} 一律 404。
    """
    router = SimpleRouter(trailing_slash=False)
    detail_route = router.routes[_DETAIL_ROUTE_INDEX]._replace(mapping=detail_methods)
    if detail_methods:
        router.routes = [
            *router.routes[:_DETAIL_ROUTE_INDEX],
            detail_route,
            *router.routes[_DETAIL_ROUTE_INDEX + 1 :],
        ]
    else:
        router.routes = [
            *router.routes[:_DETAIL_ROUTE_INDEX],
            *router.routes[_DETAIL_ROUTE_INDEX + 1 :],
        ]
    return router
