from django.contrib import admin

from .models import StatusTransitionLog


@admin.register(StatusTransitionLog)
class StatusTransitionLogAdmin(admin.ModelAdmin):
    list_display = [
        "content_type",
        "object_id",
        "from_status",
        "to_status",
        "user",
        "created_at",
    ]
    list_filter = ["content_type", "from_status", "to_status"]
    readonly_fields = [
        "content_type",
        "object_id",
        "from_status",
        "to_status",
        "user",
        "created_at",
    ]
    ordering = ["-created_at"]
