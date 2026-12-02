"""Modelos heredados de perfiles y resultados diarios persistidos."""

from django.db import models


class Player(models.Model):
    nickname = models.CharField(max_length=16)
    nickname_key = models.CharField(max_length=16, unique=True)
    uuid = models.CharField(max_length=32)
    avatar_url = models.URLField(max_length=500)
    profile_checked_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """Devuelve el nickname para las vistas administrativas."""
        return self.nickname


class DailyChallenge(models.Model):
    class Mode(models.TextChoices):
        BLOCK = "block", "Bloques"
        ITEM = "item", "Objetos"
        MOB = "mob", "Criaturas"
        CRAFTING = "crafting", "Crafteo"

    class Difficulty(models.TextChoices):
        NORMAL = "normal", "Normal"
        HARD = "hard", "Difícil"

    day = models.DateField()
    mode = models.CharField(max_length=12, choices=Mode.choices)
    difficulty = models.CharField(max_length=8, choices=Difficulty.choices)
    target_id = models.CharField(max_length=120)
    target_name = models.CharField(max_length=120)
    target_snapshot = models.JSONField()
    dataset_version = models.CharField(max_length=20, default="1.21.4")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("day", "mode", "difficulty"),
                name="unique_daily_mode_difficulty",
            )
        ]
        ordering = ("day", "mode", "difficulty")

    def __str__(self):
        """Resume la fecha, modo y dificultad del reto."""
        return f"{self.day} {self.mode}/{self.difficulty}"


class Guess(models.Model):
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    challenge = models.ForeignKey(DailyChallenge, on_delete=models.CASCADE)
    guessed_id = models.CharField(max_length=120)
    guessed_name = models.CharField(max_length=120)
    feedback = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("player", "challenge", "guessed_id"),
                name="unique_player_guess_per_challenge",
            )
        ]
        ordering = ("created_at", "id")


class DailyResult(models.Model):
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    challenge = models.ForeignKey(DailyChallenge, on_delete=models.CASCADE)
    attempts = models.PositiveSmallIntegerField()
    solved = models.BooleanField()
    streak = models.PositiveIntegerField(default=0)
    finished_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("player", "challenge"),
                name="unique_player_daily_result",
            )
        ]
        ordering = ("attempts", "finished_at")
