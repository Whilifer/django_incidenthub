from django.contrib import admin

from .models import Incident, IncidentHistory


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "priority",
        "assignee",
        "created_by",
        "response_deadline",
        "created_at",
    )
    list_filter = ("status", "priority")
    search_fields = ("title", "description")
    readonly_fields = ("created_at", "updated_at")


@admin.register(IncidentHistory)
class IncidentHistoryAdmin(admin.ModelAdmin):
    list_display = ("incident", "actor", "action", "created_at")
    list_filter = ("action",)
    search_fields = ("incident__title", "actor__username")
    readonly_fields = ("created_at",)
