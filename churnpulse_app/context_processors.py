"""Template context processors for ChurnPulse AI."""

from churnpulse_app.models import UserProfile


def user_profile_context(request):
    profile = None
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(
            user=request.user,
            defaults={"role": UserProfile.ROLE_ADMIN if request.user.is_superuser else UserProfile.ROLE_ANALYST},
        )
    return {
        "user_profile": profile,
        "role_choices": UserProfile.ROLE_CHOICES,
    }
