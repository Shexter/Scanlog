"""Authentication, user management, and cohort serializers."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Cohort, User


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


class CohortSerializer(serializers.ModelSerializer[Cohort]):
    learners: Any = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.filter(role=User.Role.LEARNER),
        required=False,
    )
    reviewers: Any = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.filter(role=User.Role.REVIEWER),
        required=False,
    )

    class Meta:
        model = Cohort
        fields = (
            "id",
            "name",
            "slug",
            "program_director",
            "learners",
            "reviewers",
            "created_at",
        )
        read_only_fields = ("id", "created_at")
