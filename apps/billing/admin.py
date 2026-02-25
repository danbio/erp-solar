from django.contrib import admin

from .models import Invoice, PaymentEntry


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = [
        "number",
        "contract",
        "description",
        "value",
        "due_date",
        "status",
        "is_entry",
        "is_complement",
    ]
    list_filter = ["status", "is_entry", "is_complement"]
    search_fields = ["number", "contract__code", "contract__lead__name"]
    readonly_fields = ["number", "created_at", "updated_at", "created_by"]
    ordering = ["-created_at"]


@admin.register(PaymentEntry)
class PaymentEntryAdmin(admin.ModelAdmin):
    list_display = [
        "invoice",
        "amount",
        "method",
        "paid_at",
        "confirmed",
        "confirmed_at",
        "confirmed_by",
    ]
    list_filter = ["confirmed", "method"]
    search_fields = ["invoice__number", "transaction_id"]
    readonly_fields = [
        "confirmed_at",
        "confirmed_by",
        "created_at",
        "updated_at",
        "created_by",
    ]
    ordering = ["-paid_at"]
