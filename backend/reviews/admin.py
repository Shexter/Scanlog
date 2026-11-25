from __future__ import annotations

from django.contrib import admin

from .models import FeedbackNote, Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("clip", "reviewer", "average_score", "is_passing", "submitted_at")
    list_filter = ("is_passing",)


@admin.register(FeedbackNote)
class FeedbackNoteAdmin(admin.ModelAdmin):
    list_display = ("clip", "author", "timestamp_ms", "parent", "created_at")
