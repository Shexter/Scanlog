"""Shared pytest configuration ensuring in-memory cache isolation across tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _reset_django_cache_between_tests() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()
