"""Database models for ChurnPulse AI users, roles, profiles, and retention logs."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


AVATAR_PRESETS = [
    ("pulse-cyan", "Pulse Cyan"),
    ("emerald-shield", "Emerald Shield"),
    ("amber-spark", "Amber Spark"),
    ("violet-orbit", "Violet Orbit"),
    ("rose-signal", "Rose Signal"),
    ("slate-core", "Slate Core"),
]


class UserProfile(models.Model):
    """Extended profile storing role, profile picture, and organization metadata."""

    ROLE_ADMIN = "admin"
    ROLE_MANAGER = "business_manager"
    ROLE_ANALYST = "data_analyst"

    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_MANAGER, "Business Manager"),
        (ROLE_ANALYST, "Data Analyst"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=32, choices=ROLE_CHOICES, default=ROLE_ANALYST)
    profile_pic = models.ImageField(upload_to="profile_pics/", blank=True, null=True)
    avatar_preset = models.CharField(max_length=32, choices=AVATAR_PRESETS, default="pulse-cyan")
    department = models.CharField(max_length=100, blank=True, default="Customer Retention")
    phone = models.CharField(max_length=30, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.user.username} ({self.get_role_display()})"

    @property
    def display_name(self) -> str:
        full = self.user.get_full_name().strip()
        return full if full else self.user.username

    @property
    def initials(self) -> str:
        parts = self.display_name.split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        return self.display_name[:2].upper()

    @property
    def role_badge_class(self) -> str:
        if self.role == self.ROLE_ADMIN:
            return "role-admin"
        if self.role == self.ROLE_MANAGER:
            return "role-manager"
        return "role-analyst"


class RetentionCampaignLog(models.Model):
    """Audit log of retention actions triggered by Business Managers or Admins."""

    customer_id = models.CharField(max_length=32)
    offer_code = models.CharField(max_length=40)
    action_title = models.CharField(max_length=120)
    churn_probability = models.FloatField()
    notes = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="retention_logs")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.customer_id} - {self.offer_code}"


@receiver(post_save, sender=User)
def ensure_user_profile(sender, instance: User, created: bool, **kwargs) -> None:
    """Automatically create a UserProfile whenever a Django User is created."""
    if created:
        default_role = UserProfile.ROLE_ADMIN if instance.is_superuser else UserProfile.ROLE_ANALYST
        UserProfile.objects.get_or_create(user=instance, defaults={"role": default_role})
