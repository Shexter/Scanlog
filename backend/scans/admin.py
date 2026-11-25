from __future__ import annotations

from django.contrib import admin

from .models import Clip, RedactionBox


class RedactionBoxInline(admin.TabularInline):
    model = RedactionBox
    extra = 0


@admin.register(Clip)
class ClipAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "learner",
        "scan_type",
        "assigned_reviewer",
        "pipeline_status",
        "redaction_status",
        "created_at",
    )
    list_filter = ("redaction_status", "pipeline_status", "media_format", "scan_type")
    inlines = [RedactionBoxInline]


@admin.register(RedactionBox)
class RedactionBoxAdmin(admin.ModelAdmin):
    list_display = ("id", "clip", "source", "x", "y", "width", "height", "confidence")
    list_filter = ("source",)
