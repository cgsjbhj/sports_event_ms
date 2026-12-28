"""接口层的公共基类。"""

from rest_framework.permissions import AllowAny
from rest_framework.views import APIView


class BaseAPIView(APIView):
    """声明 serializer_class 后即可用 get_serializer() 取序列化器。

    异常处理器靠 get_serializer() 找到字段的中文名，把校验信息写成「学号：…」，
    所以所有带入参校验的视图都从本类继承。
    """

    serializer_class = None

    def get_serializer_context(self):
        return {"request": self.request, "view": self, "format": self.format_kwarg}

    def get_serializer(self, *args, **kwargs):
        if self.serializer_class is None:
            raise AssertionError(f"{self.__class__.__name__} 没有声明 serializer_class")
        kwargs.setdefault("context", self.get_serializer_context())
        return self.serializer_class(*args, **kwargs)


class PublicAPIView(BaseAPIView):
    """公开接口：不需要登录，也不解析 Token（产品方案 6.2 节权限一栏标「公开」的接口）。

    不解析 Token 是为了不让过期的 Token 影响公开页面：带着失效 Token 的访客照样能浏览赛事。
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        """DRF 只在拿得到认证头时才保留 401，否则改成 403。
        登录失败要按方案返回 401，所以这里直接给出认证头。"""
        return 'Bearer realm="api"'


class PublicActionsMixin:
    """视图集里既有公开动作、又有需要登录的动作时混入：PUBLIC_ACTIONS 里的动作不要求登录。

    取认证类发生在 initialize_request 里，早于 view.action 的赋值，所以这里从路由表按请求方法
    查出当前动作，不能用 self.action。公开的动作默认不解析 Token；optional_authentication 为真时
    照常解析（配合可选认证类），带着 Token 的请求会被识别出用户，没带则按未登录处理。
    """

    PUBLIC_ACTIONS = ()
    optional_authentication = False

    def request_action(self):
        """当前请求对应的动作名"""
        return self.action_map.get(self.request.method.lower())

    def get_authenticators(self):
        if self.request_action() in self.PUBLIC_ACTIONS and not self.optional_authentication:
            return []
        return super().get_authenticators()

    def get_permissions(self):
        if self.request_action() in self.PUBLIC_ACTIONS:
            return [AllowAny()]
        return super().get_permissions()
