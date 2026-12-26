"""接口层的公共基类。"""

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
