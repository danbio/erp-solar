from django.contrib import admin

from .models import Contract


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "lead",
        "status",
        "payment_entry_status",
        "kwp",
        "total_value",
        "entry_value",
        "created_at",
    ]
    list_filter = ["status", "payment_entry_status"]
    search_fields = ["code", "lead__name", "lead__email"]
    readonly_fields = [
        "code",
        "created_at",
        "updated_at",
        "created_by",
        "payment_confirmed_at",
        "payment_confirmed_by",
    ]
    ordering = ["-created_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("lead")
