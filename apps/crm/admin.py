from django.contrib import admin

from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "email",
        "phone",
        "status",
        "source",
        "estimated_kwp",
        "created_at",
    ]
    list_filter = ["status", "source"]
    search_fields = ["name", "email", "company"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["-created_at"]
