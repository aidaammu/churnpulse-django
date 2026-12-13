"""URL path definitions for ChurnPulse AI pages, roles, and ML REST API."""

from django.urls import path
from churnpulse_app import views

urlpatterns = [
    # Public & Auth Pages
    path("", views.landing_view, name="landing"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),

    # Authenticated Core Hub & Interactive Analytics Dashboard
    path("home/", views.home_view, name="home"),
    path("dashboard/", views.dashboard_view, name="dashboard"),

    # User Profile & Security
    path("profile/", views.profile_view, name="profile"),
    path("profile/edit/", views.edit_profile_view, name="edit_profile"),
    path("profile/change-password/", views.change_password_view, name="change_password"),

    # Role-Based Workspaces (Admin, Business Manager, Data Analyst)
    path("role/admin/", views.admin_dashboard_view, name="admin_dashboard"),
    path("role/manager/", views.manager_dashboard_view, name="manager_dashboard"),
    path("role/analyst/", views.analyst_dashboard_view, name="analyst_dashboard"),

    # Machine Learning REST API Endpoints
    path("api/health", views.api_health, name="api_health"),
    path("api/overview", views.api_overview, name="api_overview"),
    path("api/customers", views.api_customers, name="api_customers"),
    path("api/customers/<str:customer_id>", views.api_customer_detail, name="api_customer_detail"),
    path("api/predict", views.api_predict, name="api_predict"),
    path("api/simulate", views.api_simulate, name="api_simulate"),
    path("api/batch-score", views.api_batch_score, name="api_batch_score"),
    path("api/batch-sample", views.api_batch_sample, name="api_batch_sample"),
    path("api/retrain", views.api_retrain, name="api_retrain"),
    path("api/export/retention-report", views.api_export_retention_report, name="api_export_retention_report"),
]
