"""Validaciones de entrada para los endpoints del juego."""

from rest_framework import serializers


class NicknameSerializer(serializers.Serializer):
    nickname = serializers.CharField(min_length=3, max_length=16)


class GuessSubmissionSerializer(serializers.Serializer):
    guess_id = serializers.CharField(max_length=120)
    attempt_number = serializers.IntegerField(min_value=1)


class RecipeSubmissionSerializer(serializers.Serializer):
    grid = serializers.ListField(
        child=serializers.CharField(max_length=120, allow_null=True),
        min_length=9,
        max_length=9,
    )
    discovered_ids = serializers.ListField(
        child=serializers.CharField(max_length=120),
        max_length=40,
        required=False,
        default=list,
    )
    found_egg_ids = serializers.ListField(
        child=serializers.CharField(max_length=120),
        max_length=100,
        required=False,
        default=list,
    )
