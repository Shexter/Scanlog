from __future__ import annotations

from django.contrib import admin

from .models import CredentialingThreshold, Rubric, RubricCriterion, ScanType


class RubricCriterionInline(admin.TabularInline):
    model = RubricCriterion
    extra = 1


@admin.register(ScanType)
class ScanTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "created_at")
    search_fields = ("name", "code")


@admin.register(Rubric)
class RubricAdmin(admin.ModelAdmin):
    list_display = ("title", "scan_type", "min_passing_score", "updated_at")
    inlines = [RubricCriterionInline]


@admin.register(RubricCriterion)
class RubricCriterionAdmin(admin.ModelAdmin):
    list_display = ("label", "slug", "rubric", "order")


@admin.register(CredentialingThreshold)
class CredentialingThresholdAdmin(admin.ModelAdmin):
    list_display = ("scan_type", "required_reviewed_scans", "is_illustrative_example", "updated_at")
