"""Celery application bootstrap for ScanLog."""

from __future__ import annotations

import os

from celery import Celery

# LEARN: Unlike FastAPI BackgroundTasks, Celery runs in a separate worker process
# and needs DJANGO_SETTINGS_MODULE set before autodiscovering tasks across apps.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("scanlog")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
