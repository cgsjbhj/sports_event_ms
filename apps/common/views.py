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
