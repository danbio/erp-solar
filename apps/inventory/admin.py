"""Admin do módulo de estoque."""

from django.contrib import admin
from django.utils.html import format_html

from .models import (
    StockEntry,
    StockEntryItem,
    StockItem,
    StockMovement,
    StockReservation,
)

# ── StockItem ─────────────────────────────────────────────────────────────────


@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "quantity_on_hand",
        "quantity_reserved",
        "quantity_available_display",
        "minimum_quantity",
        "status_badge",
        "location",
    )
    list_filter = ("product__category", "product__brand")
    search_fields = ("product__model_name", "product__brand", "location")
    readonly_fields = (
        "quantity_on_hand",
        "quantity_reserved",
        "created_at",
        "updated_at",
    )

    @admin.display(description="Disponível")
    def quantity_available_display(self, obj):
        return obj.quantity_available

    @admin.display(description="Situação")
    def status_badge(self, obj):
        if obj.is_negative:
            return format_html(
                '<span style="color:red;font-weight:bold">⚠ Negativo</span>'
            )
        if obj.is_below_minimum:
            return format_html('<span style="color:orange;">⚠ Abaixo do mínimo</span>')
        return format_html('<span style="color:green;">✓ OK</span>')


# ── StockMovement ─────────────────────────────────────────────────────────────


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "reference_date",
        "stock_item",
        "movement_type",
        "quantity",
        "unit_cost",
        "notes",
        "created_by",
    )
    list_filter = ("movement_type", "reference_date")
    search_fields = ("stock_item__product__model_name", "notes")
    readonly_fields = (
        "stock_item",
        "movement_type",
        "quantity",
        "unit_cost",
        "reference_date",
        "notes",
        "content_type",
        "object_id",
        "created_by",
        "created_at",
    )

    def has_change_permission(self, request, obj=None):
        return False  # StockMovement é imutável

    def has_delete_permission(self, request, obj=None):
        return False  # Nunca deletar movimentos


# ── StockEntry ────────────────────────────────────────────────────────────────


class StockEntryItemInline(admin.TabularInline):
    model = StockEntryItem
    extra = 1
    fields = ("product", "quantity", "unit_cost", "serial_numbers")


@admin.register(StockEntry)
class StockEntryAdmin(admin.ModelAdmin):
    list_display = ("__str__", "supplier", "entry_date", "status", "total_items")
    list_filter = ("status", "supplier", "entry_date")
    search_fields = ("entry_number", "supplier__name")
    readonly_fields = ("status", "created_at", "updated_at")
    inlines = [StockEntryItemInline]

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status == StockEntry.Status.CONFIRMED:
            return [f.name for f in obj._meta.fields]
        return self.readonly_fields


# ── StockReservation ──────────────────────────────────────────────────────────


@admin.register(StockReservation)
class StockReservationAdmin(admin.ModelAdmin):
    list_display = (
        "contract",
        "stock_item",
        "quantity_reserved",
        "quantity_dispatched",
        "status",
        "is_confirmed",
    )
    list_filter = ("status", "is_confirmed")
    search_fields = ("contract__code", "stock_item__product__model_name")
    readonly_fields = ("created_at", "updated_at")
