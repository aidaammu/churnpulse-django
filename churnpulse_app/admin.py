"""Django Admin registrations for ChurnPulse AI."""

from django.contrib import admin
from churnpulse_app.models import RetentionCampaignLog, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "department", "avatar_preset", "updated_at")
    list_filter = ("role", "department")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")


@admin.register(RetentionCampaignLog)
class RetentionCampaignLogAdmin(admin.ModelAdmin):
    list_display = ("customer_id", "offer_code", "churn_probability", "created_by", "created_at")
    list_filter = ("offer_code",)
    search_fields = ("customer_id", "action_title")
