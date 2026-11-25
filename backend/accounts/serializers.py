"""Authentication and user profile serializers."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import User


class LoginSerializer(serializers.Serializer[dict[str, str]]):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class UserMeSerializer(serializers.ModelSerializer[User]):
    groups: Any = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "groups",
        )
        read_only_fields = fields
