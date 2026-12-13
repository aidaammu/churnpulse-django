"""Seed demo users for Admin, Business Manager, and Data Analyst roles."""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from churnpulse_app.models import UserProfile


DEMO_ACCOUNTS = [
    {
        "username": "admin_user",
        "email": "admin@churnpulse.ai",
        "first_name": "Alex",
        "last_name": "Morgan",
        "role": UserProfile.ROLE_ADMIN,
        "department": "Platform Governance",
        "avatar_preset": "violet-orbit",
        "bio": "Oversees ChurnPulse AI user roles, model governance, and automated retraining.",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "username": "manager_user",
        "email": "manager@churnpulse.ai",
        "first_name": "Maya",
        "last_name": "Patel",
        "role": UserProfile.ROLE_MANAGER,
        "department": "Customer Retention & Revenue",
        "avatar_preset": "amber-spark",
        "bio": "Leads retention campaigns, contract upgrade offers, and high-risk revenue protection.",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "username": "analyst_user",
        "email": "analyst@churnpulse.ai",
        "first_name": "Liam",
        "last_name": "Chen",
        "role": UserProfile.ROLE_ANALYST,
        "department": "Predictive Analytics",
        "avatar_preset": "pulse-cyan",
        "bio": "Monitors feature engineering, Random Forest diagnostics, and batch CSV scoring.",
        "is_staff": False,
        "is_superuser": False,
    },
]


class Command(BaseCommand):
    help = "Create or update demo accounts for Admin, Business Manager, and Data Analyst."

    def handle(self, *args, **options):
        for cfg in DEMO_ACCOUNTS:
            user, created = User.objects.get_or_create(
                username=cfg["username"],
                defaults={
                    "email": cfg["email"],
                    "first_name": cfg["first_name"],
                    "last_name": cfg["last_name"],
                    "is_staff": cfg["is_staff"],
                    "is_superuser": cfg["is_superuser"],
                },
            )
            user.email = cfg["email"]
            user.first_name = cfg["first_name"]
            user.last_name = cfg["last_name"]
            user.is_staff = cfg["is_staff"]
            user.is_superuser = cfg["is_superuser"]
            user.set_password("ChurnPulse123!")
            user.save()

            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = cfg["role"]
            profile.department = cfg["department"]
            profile.avatar_preset = cfg["avatar_preset"]
            profile.bio = cfg["bio"]
            profile.save()

            action = "Created" if created else "Updated"
            self.stdout.write(f"{action} {cfg['username']} ({cfg['role']})")
