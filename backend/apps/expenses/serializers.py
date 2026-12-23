from rest_framework import serializers

from apps.core.fields import MoneyIn
from apps.expenses.models import Expense, ExpenseCategory
from apps.services.models import Service


class ExpenseSerializer(serializers.ModelSerializer):
    service_title = serializers.CharField(source="service.title")
    artist_name = serializers.CharField(source="service.artist.user.full_name")
    submitted_by_name = serializers.CharField(source="submitted_by.full_name")
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", default=None)
    has_receipt = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = [
            "id",
            "service",
            "service_title",
            "artist_name",
            "title",
            "category",
            "amount",
            "spent_on",
            "note",
            "has_receipt",
            "status",
            "submitted_by",
            "submitted_by_name",
            "reviewed_by_name",
            "reviewed_at",
            "decision_reason",
            "created_at",
        ]

    def get_has_receipt(self, expense: Expense) -> bool:
        return bool(expense.receipt)


class ExpenseInput(serializers.Serializer):
    service = serializers.PrimaryKeyRelatedField(queryset=Service.objects.none())
    title = serializers.CharField(max_length=150)
    category = serializers.ChoiceField(choices=ExpenseCategory.choices)
    amount = MoneyIn(min_value=1)
    spent_on = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    receipt = serializers.FileField(required=False, allow_null=True)
    approve = serializers.BooleanField(default=False)

    def __init__(self, *args, services, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = services
