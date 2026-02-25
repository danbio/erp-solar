from django.contrib import admin

from .models import Contract, Proposal, ProposalItem


class ProposalItemInline(admin.TabularInline):
    model = ProposalItem
    extra = 1
    fields = [
        "product",
        "item_type",
        "brand",
        "model_name",
        "quantity",
        "unit_power_w",
        "unit_price",
    ]
    raw_id_fields = ["product"]


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "lead",
        "status",
        "system_kwp",
        "total_value",
        "cash_value",
        "rwp",
        "valid_until",
        "created_at",
    ]
    list_filter = ["status"]
    search_fields = ["code", "lead__name"]
    readonly_fields = [
        "code",
        "subtotal",
        "total_value",
        "cash_value",
        "equipment_cost",
        "service_cost",
        "rwp",
        "created_at",
        "updated_at",
        "created_by",
    ]
    ordering = ["-created_at"]
    inlines = [ProposalItemInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("lead")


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
        "sign_status",
        "created_at",
    ]
    list_filter = ["status", "payment_entry_status", "sign_status"]
    search_fields = ["code", "lead__name", "lead__email"]
    readonly_fields = [
        "code",
        "created_at",
        "updated_at",
        "created_by",
        "payment_confirmed_at",
        "payment_confirmed_by",
        "signature_token",
        "signed_at",
        "signed_ip",
        "signed_name",
    ]
    ordering = ["-created_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("lead")
