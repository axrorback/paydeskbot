from rest_framework import serializers


class MoneyOut(serializers.DecimalField):
    def __init__(self, **kwargs) -> None:
        super().__init__(max_digits=20, decimal_places=2, read_only=True, **kwargs)


class MoneyIn(serializers.DecimalField):
    def __init__(self, **kwargs) -> None:
        super().__init__(max_digits=18, decimal_places=2, **kwargs)


class PercentIn(serializers.DecimalField):
    def __init__(self, **kwargs) -> None:
        super().__init__(max_digits=5, decimal_places=2, min_value=0, max_value=100, **kwargs)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=300)


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()
