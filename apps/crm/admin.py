from django.contrib import admin

from .models import Lead, LeadActivity


class LeadActivityInline(admin.TabularInline):
    model = LeadActivity
    extra = 0
    fields = ["activity_type", "description", "scheduled_at", "completed", "created_by"]
    readonly_fields = ["created_by"]


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "email",
        "phone",
        "city",
        "status",
        "source",
        "estimated_kwp",
        "monthly_energy_cost",
        "created_at",
    ]
    list_filter = ["status", "source", "city"]
    search_fields = ["name", "email", "company", "phone"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["-created_at"]
    inlines = [LeadActivityInline]
    fieldsets = [
        (
            "Identificação",
            {
                "fields": [
                    "name",
                    "company",
                    "email",
                    "phone",
                    "city",
                    "monthly_energy_cost",
                ]
            },
        ),
        (
            "Pipeline",
            {
                "fields": [
                    "status",
                    "source",
                    "estimated_kwp",
                    "notes",
                    "lost_reason",
                ]
            },
        ),
        (
            "Auditoria",
            {
                "fields": ["created_at", "updated_at", "created_by"],
                "classes": ["collapse"],
            },
        ),
    ]


@admin.register(LeadActivity)
class LeadActivityAdmin(admin.ModelAdmin):
    list_display = ["lead", "activity_type", "completed", "scheduled_at", "created_at"]
    list_filter = ["activity_type", "completed"]
    search_fields = ["lead__name", "description"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
