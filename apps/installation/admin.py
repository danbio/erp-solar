from django.contrib import admin

from .models import WorkOrder


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "contract",
        "status",
        "assigned_to",
        "scheduled_date",
        "started_at",
        "completed_at",
    ]
    list_filter = ["status"]
    search_fields = ["code", "contract__code", "contract__lead__name"]
    readonly_fields = [
        "code",
        "created_at",
        "updated_at",
        "created_by",
        "started_at",
        "completed_at",
    ]
    ordering = ["scheduled_date"]
