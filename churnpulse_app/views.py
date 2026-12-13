"""Views for ChurnPulse AI web pages, role workspaces, and ML REST API."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from backend.ml_pipeline import ALL_FEATURES, DEFAULT_DATASET_PATH, ChurnPulseEngine
from churnpulse_app.forms import EditProfileForm, RegisterForm, StyledPasswordChangeForm
from churnpulse_app.models import AVATAR_PRESETS, RetentionCampaignLog, UserProfile


@lru_cache(maxsize=1)
def get_engine() -> ChurnPulseEngine:
    engine = ChurnPulseEngine()
    engine.load_or_train()
    return engine


def _parse_threshold(raw_value: Any, default: float = 0.70) -> float:
    try:
        val = float(raw_value)
    except (TypeError, ValueError):
        return default
    if val > 1.0:
        val = val / 100.0
    return max(0.05, min(0.95, val))


def _get_user_role(user: User) -> str:
    if not user.is_authenticated:
        return ""
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={"role": UserProfile.ROLE_ADMIN if user.is_superuser else UserProfile.ROLE_ANALYST},
    )
    return profile.role


# ==============================================================================
# PUBLIC & AUTHENTICATION PAGES
# ==============================================================================


def landing_view(request: HttpRequest) -> HttpResponse:
    overview = get_engine().get_overview(threshold=0.70)
    return render(
        request,
        "landing.html",
        {
            "kpis": overview["kpis"],
            "contract_breakdown": overview["contract_breakdown"],
            "model_metrics": overview["model_metrics"],
        },
    )


@require_http_methods(["GET", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        username = identifier

        # Allow login by email as well as username
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                username = matched.username

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.profile.display_name}.")
            next_url = request.GET.get("next") or "home"
            return redirect(next_url)

        messages.error(request, "Invalid username/email or password.")

    return render(request, "login.html")


@require_http_methods(["GET", "POST"])
def register_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            profile = user.profile
            profile.role = form.cleaned_data["role"]
            profile.department = form.cleaned_data.get("department") or "Customer Retention"
            profile.avatar_preset = form.cleaned_data.get("avatar_preset") or "pulse-cyan"
            if form.cleaned_data.get("profile_pic"):
                profile.profile_pic = form.cleaned_data["profile_pic"]
            profile.save()

            login(request, user)
            messages.success(
                request,
                f"Account created! Signed in as {profile.get_role_display()}.",
            )
            return redirect("home")
    else:
        form = RegisterForm()

    return render(
        request,
        "register.html",
        {
            "form": form,
            "avatar_presets": AVATAR_PRESETS,
            "role_choices": UserProfile.ROLE_CHOICES,
        },
    )


def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("landing")


# ==============================================================================
# AUTHENTICATED HOME, PROFILE & SETTINGS PAGES
# ==============================================================================


@login_required
def home_view(request: HttpRequest) -> HttpResponse:
    engine = get_engine()
    overview = engine.get_overview(threshold=0.70)
    high_risk = engine.list_customers(risk_tier="high", sort_by="churn_desc", page=1, page_size=5, threshold=0.70)
    role = _get_user_role(request.user)
    recent_logs = RetentionCampaignLog.objects.select_related("created_by")[:5]

    role_route = {
        UserProfile.ROLE_ADMIN: "admin_dashboard",
        UserProfile.ROLE_MANAGER: "manager_dashboard",
        UserProfile.ROLE_ANALYST: "analyst_dashboard",
    }.get(role, "dashboard")

    return render(
        request,
        "home.html",
        {
            "kpis": overview["kpis"],
            "model_metrics": overview["model_metrics"],
            "contract_breakdown": overview["contract_breakdown"],
            "high_risk_sample": high_risk["items"],
            "recent_logs": recent_logs,
            "role_route": role_route,
        },
    )


@login_required
def dashboard_view(request: HttpRequest) -> HttpResponse:
    """Interactive ChurnPulse AI Analytics Cockpit (all 5 ML views)."""
    return render(request, "dashboard.html")


@login_required
def profile_view(request: HttpRequest) -> HttpResponse:
    profile = request.user.profile
    user_logs = RetentionCampaignLog.objects.filter(created_by=request.user)[:8]
    return render(
        request,
        "profile.html",
        {
            "profile": profile,
            "user_logs": user_logs,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile_view(request: HttpRequest) -> HttpResponse:
    user = request.user
    profile = user.profile

    if request.method == "POST":
        form = EditProfileForm(request.POST, request.FILES)
        if form.is_valid():
            user.first_name = form.cleaned_data["first_name"]
            user.last_name = form.cleaned_data["last_name"]
            user.email = form.cleaned_data["email"]
            user.save()

            profile.department = form.cleaned_data.get("department", "")
            profile.phone = form.cleaned_data.get("phone", "")
            profile.bio = form.cleaned_data.get("bio", "")
            if form.cleaned_data.get("role"):
                profile.role = form.cleaned_data["role"]
            if form.cleaned_data.get("avatar_preset"):
                profile.avatar_preset = form.cleaned_data["avatar_preset"]

            if form.cleaned_data.get("clear_profile_pic"):
                if profile.profile_pic:
                    profile.profile_pic.delete(save=False)
                profile.profile_pic = None
            elif form.cleaned_data.get("profile_pic"):
                profile.profile_pic = form.cleaned_data["profile_pic"]

            profile.save()
            messages.success(request, "Profile and avatar updated successfully.")
            return redirect("profile")
    else:
        form = EditProfileForm(
            initial={
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
                "role": profile.role,
                "department": profile.department,
                "phone": profile.phone,
                "bio": profile.bio,
                "avatar_preset": profile.avatar_preset,
            }
        )

    return render(
        request,
        "edit_profile.html",
        {
            "form": form,
            "profile": profile,
            "avatar_presets": AVATAR_PRESETS,
            "role_choices": UserProfile.ROLE_CHOICES,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def change_password_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Your password has been changed successfully.")
            return redirect("profile")
    else:
        form = StyledPasswordChangeForm(request.user)

    return render(request, "change_password.html", {"form": form})


# ==============================================================================
# ROLE WORKSPACES: ADMIN, BUSINESS MANAGER, DATA ANALYST
# ==============================================================================


@login_required
@require_http_methods(["GET", "POST"])
def admin_dashboard_view(request: HttpRequest) -> HttpResponse:
    role = _get_user_role(request.user)
    if role != UserProfile.ROLE_ADMIN:
        messages.warning(request, "Admin workspace is restricted to Admin accounts. You can switch roles in Edit Profile for demo testing.")
        return redirect("home")

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_role":
            target_id = request.POST.get("user_id")
            new_role = request.POST.get("role")
            target_user = get_object_or_404(User, pk=target_id)
            if new_role in dict(UserProfile.ROLE_CHOICES):
                target_user.profile.role = new_role
                target_user.profile.save()
                messages.success(request, f"Updated {target_user.username}'s role to {target_user.profile.get_role_display()}.")
        elif action == "toggle_active":
            target_id = request.POST.get("user_id")
            target_user = get_object_or_404(User, pk=target_id)
            if target_user != request.user:
                target_user.is_active = not target_user.is_active
                target_user.save()
                state_label = "activated" if target_user.is_active else "deactivated"
                messages.info(request, f"Account {target_user.username} {state_label}.")
        return redirect("admin_dashboard")

    profiles = UserProfile.objects.select_related("user").order_by("user__username")
    overview = get_engine().get_overview(threshold=0.70)
    role_counts = {
        "admin": profiles.filter(role=UserProfile.ROLE_ADMIN).count(),
        "business_manager": profiles.filter(role=UserProfile.ROLE_MANAGER).count(),
        "data_analyst": profiles.filter(role=UserProfile.ROLE_ANALYST).count(),
    }

    return render(
        request,
        "admin_dashboard.html",
        {
            "profiles": profiles,
            "role_counts": role_counts,
            "role_choices": UserProfile.ROLE_CHOICES,
            "overview": overview,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def manager_dashboard_view(request: HttpRequest) -> HttpResponse:
    role = _get_user_role(request.user)
    if role not in (UserProfile.ROLE_MANAGER, UserProfile.ROLE_ADMIN):
        messages.warning(request, "Business Manager workspace requires Business Manager or Admin role.")
        return redirect("home")

    if request.method == "POST":
        cid = request.POST.get("customer_id", "").strip()
        offer_code = request.POST.get("offer_code", "").strip()
        action_title = request.POST.get("action_title", "").strip()
        churn_prob = float(request.POST.get("churn_probability", 0) or 0)
        notes = request.POST.get("notes", "").strip()
        if cid and offer_code:
            RetentionCampaignLog.objects.create(
                customer_id=cid,
                offer_code=offer_code,
                action_title=action_title,
                churn_probability=churn_prob,
                notes=notes,
                created_by=request.user,
            )
            messages.success(request, f"Retention offer {offer_code} logged for customer {cid}.")
        return redirect("manager_dashboard")

    engine = get_engine()
    overview = engine.get_overview(threshold=0.70)
    queue = engine.list_customers(risk_tier="high", sort_by="churn_desc", page=1, page_size=12, threshold=0.70)
    logs = RetentionCampaignLog.objects.select_related("created_by")[:10]

    return render(
        request,
        "manager_dashboard.html",
        {
            "kpis": overview["kpis"],
            "contract_breakdown": overview["contract_breakdown"],
            "high_risk_queue": queue["items"],
            "campaign_logs": logs,
        },
    )


@login_required
def analyst_dashboard_view(request: HttpRequest) -> HttpResponse:
    role = _get_user_role(request.user)
    if role not in (UserProfile.ROLE_ANALYST, UserProfile.ROLE_ADMIN):
        messages.warning(request, "Data Analyst workspace requires Data Analyst or Admin role.")
        return redirect("home")

    overview = get_engine().get_overview(threshold=0.70)
    return render(
        request,
        "analyst_dashboard.html",
        {
            "model_metrics": overview["model_metrics"],
            "cleaning_stats": overview["cleaning_stats"],
            "scaler_summary": overview["scaler_summary"],
            "encoding_catalog": overview["encoding_catalog"],
            "feature_importances": overview["feature_importances"],
        },
    )


# ==============================================================================
# MACHINE LEARNING REST API ENDPOINTS
# ==============================================================================


@require_GET
def api_health(request: HttpRequest) -> JsonResponse:
    engine = get_engine()
    return JsonResponse(
        {
            "status": "ok",
            "service": "ChurnPulse AI",
            "model_loaded": engine.model is not None,
            "total_records": int(len(engine.scored_df)) if engine.scored_df is not None else 0,
            "features_count": len(ALL_FEATURES),
        }
    )


@require_GET
def api_overview(request: HttpRequest) -> JsonResponse:
    threshold = _parse_threshold(request.GET.get("threshold"), 0.70)
    return JsonResponse(get_engine().get_overview(threshold=threshold))


@require_GET
def api_customers(request: HttpRequest) -> JsonResponse:
    search = request.GET.get("search", "")
    risk_tier = request.GET.get("risk_tier", "all")
    contract = request.GET.get("contract", "all")
    sort_by = request.GET.get("sort_by", "churn_desc")
    threshold = _parse_threshold(request.GET.get("threshold"), 0.70)
    try:
        page = int(request.GET.get("page", 1))
        page_size = min(100, max(5, int(request.GET.get("page_size", 15))))
    except ValueError:
        page, page_size = 1, 15

    return JsonResponse(
        get_engine().list_customers(
            search=search,
            risk_tier=risk_tier,
            contract=contract,
            sort_by=sort_by,
            page=page,
            page_size=page_size,
            threshold=threshold,
        )
    )


@require_GET
def api_customer_detail(request: HttpRequest, customer_id: str) -> JsonResponse:
    threshold = _parse_threshold(request.GET.get("threshold"), 0.70)
    detail = get_engine().get_customer_detail(customer_id, threshold=threshold)
    if detail is None:
        return JsonResponse({"error": f"Customer '{customer_id}' not found"}, status=404)
    return JsonResponse(detail)


@csrf_exempt
@require_POST
def api_predict(request: HttpRequest) -> JsonResponse:
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = {}
    threshold = _parse_threshold(payload.pop("threshold", request.GET.get("threshold")), 0.70)
    try:
        return JsonResponse(get_engine().predict_single(payload, threshold=threshold))
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@require_POST
def api_simulate(request: HttpRequest) -> JsonResponse:
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = {}

    engine = get_engine()
    threshold = _parse_threshold(payload.get("threshold"), 0.70)
    customer_id = payload.get("customerID")
    overrides = payload.get("overrides") or {}

    base_record: dict[str, Any] = {}
    if customer_id and engine.scored_df is not None:
        match = engine.scored_df[engine.scored_df["customerID"] == customer_id]
        if not match.empty:
            base_record = match.iloc[0].to_dict()
    if not base_record and isinstance(payload.get("baseline"), dict):
        base_record = dict(payload["baseline"])
    if not base_record:
        base_record = dict(engine.baseline_reference)
        base_record["customerID"] = "SIM-CUSTOM"

    simulated_record = {**base_record, **overrides}
    if "TotalCharges" not in overrides:
        try:
            sim_tenure = float(simulated_record.get("tenure", 1))
            sim_monthly = float(simulated_record.get("MonthlyCharges", 65))
            base_tenure = float(base_record.get("tenure", 1))
            base_monthly = float(base_record.get("MonthlyCharges", 65))
            if sim_tenure != base_tenure or sim_monthly != base_monthly:
                simulated_record["TotalCharges"] = round(max(sim_tenure, 1.0) * sim_monthly, 2)
        except (TypeError, ValueError):
            pass

    baseline_result = engine.predict_single(base_record, threshold=threshold)
    simulated_result = engine.predict_single(simulated_record, threshold=threshold)
    delta_pct = round(simulated_result["churn_percent"] - baseline_result["churn_percent"], 1)

    return JsonResponse(
        {
            "baseline": baseline_result,
            "simulated": simulated_result,
            "delta_percent": delta_pct,
            "risk_reduced": delta_pct < 0,
        }
    )


@csrf_exempt
@require_POST
def api_batch_score(request: HttpRequest) -> JsonResponse:
    threshold = _parse_threshold(request.POST.get("threshold") or request.GET.get("threshold"), 0.70)
    csv_text = ""

    if "file" in request.FILES:
        uploaded = request.FILES["file"]
        csv_text = uploaded.read().decode("utf-8-sig", errors="replace")
    else:
        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            body = {}
        if "threshold" in body:
            threshold = _parse_threshold(body["threshold"], threshold)
        csv_text = str(body.get("csv_text", ""))

    if not csv_text.strip():
        return JsonResponse({"error": "No CSV content provided"}, status=400)

    try:
        return JsonResponse(get_engine().score_batch_csv(csv_text, threshold=threshold))
    except Exception as exc:
        return JsonResponse({"error": f"Failed to parse or score CSV: {exc}"}, status=400)


@require_GET
def api_batch_sample(request: HttpRequest) -> HttpResponse:
    engine = get_engine()
    assert engine.cleaned_df is not None
    sample_df = engine.cleaned_df.drop(columns=["Churn"], errors="ignore").sample(
        n=min(25, len(engine.cleaned_df)), random_state=7
    )
    resp = HttpResponse(sample_df.to_csv(index=False), content_type="text/csv")
    resp["Content-Disposition"] = "attachment; filename=churnpulse_sample_batch.csv"
    return resp


@require_GET
def api_export_retention_report(request: HttpRequest) -> HttpResponse:
    threshold = _parse_threshold(request.GET.get("threshold"), 0.70)
    csv_data = get_engine().export_retention_report_csv(threshold=threshold)
    resp = HttpResponse(csv_data, content_type="text/csv")
    resp["Content-Disposition"] = "attachment; filename=churnpulse_retention_report.csv"
    return resp


@csrf_exempt
@require_POST
def api_retrain(request: HttpRequest) -> JsonResponse:
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        body = {}
    use_grid_search = bool(body.get("use_grid_search", False))
    engine = get_engine()
    metrics = engine.train(DEFAULT_DATASET_PATH, use_grid_search=use_grid_search)
    return JsonResponse(
        {
            "status": "retrained",
            "grid_search": use_grid_search,
            "metrics": metrics,
            "cleaning_stats": engine.cleaning_stats,
        }
    )
