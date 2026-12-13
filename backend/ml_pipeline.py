"""ChurnPulse AI - Telco Customer Churn ML Pipeline & Data Engine.

Implements:
- Realistic 7,043-record Telco Customer Churn dataset generation (if no external CSV provided)
- Automated cleaning pipeline: numeric coercion on TotalCharges + median imputation
- Multi-feature LabelEncoder for 16 categorical dimensions + StandardScaler for numerical features
- 80/20 stratified train-test split and RandomForestClassifier (+ optional GridSearchCV tuning)
- Per-customer Feature Impact Inspector & Automated Action Engine
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ARTIFACT_DIR = BASE_DIR / "artifacts"
DEFAULT_DATASET_PATH = DATA_DIR / "telco_churn.csv"
MODEL_BUNDLE_PATH = ARTIFACT_DIR / "churn_model_bundle.joblib"

CATEGORICAL_FEATURES = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
]

NUMERICAL_FEATURES = ["tenure", "MonthlyCharges", "TotalCharges"]
ALL_FEATURES = CATEGORICAL_FEATURES + NUMERICAL_FEATURES
TARGET_COLUMN = "Churn"

FEATURE_LABELS = {
    "gender": "Gender",
    "SeniorCitizen": "Senior Citizen",
    "Partner": "Partner",
    "Dependents": "Dependents",
    "PhoneService": "Phone Service",
    "MultipleLines": "Multiple Lines",
    "InternetService": "Internet Service",
    "OnlineSecurity": "Online Security",
    "OnlineBackup": "Online Backup",
    "DeviceProtection": "Device Protection",
    "TechSupport": "Tech Support",
    "StreamingTV": "Streaming TV",
    "StreamingMovies": "Streaming Movies",
    "Contract": "Contract Type",
    "PaperlessBilling": "Paperless Billing",
    "PaymentMethod": "Payment Method",
    "tenure": "Tenure (Months)",
    "MonthlyCharges": "Monthly Charges ($)",
    "TotalCharges": "Total Charges ($)",
}


def generate_telco_dataset(output_path: Path = DEFAULT_DATASET_PATH, n_rows: int = 7043, seed: int = 42) -> Path:
    """Generate a realistic 7,043-row Telco Customer Churn CSV matching standard IBM schema & stats."""
    rng = np.random.default_rng(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    customer_ids = [f"{rng.integers(1000, 9999)}-{''.join(rng.choice(list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 5))}" for _ in range(n_rows)]
    # Ensure unique customer IDs
    seen = set()
    for i in range(n_rows):
        cid = customer_ids[i]
        while cid in seen:
            cid = f"{rng.integers(1000, 9999)}-{''.join(rng.choice(list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 5))}"
        seen.add(cid)
        customer_ids[i] = cid

    gender = rng.choice(["Male", "Female"], size=n_rows, p=[0.505, 0.495])
    senior = rng.choice(["No", "Yes"], size=n_rows, p=[0.838, 0.162])
    partner = rng.choice(["Yes", "No"], size=n_rows, p=[0.483, 0.517])
    dependents = np.where(
        partner == "Yes",
        rng.choice(["Yes", "No"], size=n_rows, p=[0.46, 0.54]),
        rng.choice(["Yes", "No"], size=n_rows, p=[0.15, 0.85]),
    )

    contract = rng.choice(
        ["Month-to-month", "One year", "Two year"],
        size=n_rows,
        p=[0.550, 0.209, 0.241],
    )

    # Tenure correlates strongly with contract length
    tenure = np.zeros(n_rows, dtype=int)
    for i, c in enumerate(contract):
        if c == "Month-to-month":
            tenure[i] = int(np.clip(rng.exponential(scale=16) + 1, 0, 72))
        elif c == "One year":
            tenure[i] = int(np.clip(rng.normal(loc=42, scale=18), 1, 72))
        else:
            tenure[i] = int(np.clip(rng.normal(loc=57, scale=14), 2, 72))

    phone_service = rng.choice(["Yes", "No"], size=n_rows, p=[0.903, 0.097])
    multiple_lines = np.where(
        phone_service == "No",
        "No phone service",
        rng.choice(["Yes", "No"], size=n_rows, p=[0.467, 0.533]),
    )

    internet_service = rng.choice(
        ["Fiber optic", "DSL", "No"],
        size=n_rows,
        p=[0.440, 0.344, 0.216],
    )

    def internet_addon(yes_prob_fiber: float, yes_prob_dsl: float) -> np.ndarray:
        vals = np.empty(n_rows, dtype=object)
        for i, inet in enumerate(internet_service):
            if inet == "No":
                vals[i] = "No internet service"
            elif inet == "Fiber optic":
                vals[i] = "Yes" if rng.random() < yes_prob_fiber else "No"
            else:
                vals[i] = "Yes" if rng.random() < yes_prob_dsl else "No"
        return vals

    online_security = internet_addon(0.28, 0.49)
    online_backup = internet_addon(0.42, 0.47)
    device_protection = internet_addon(0.43, 0.45)
    tech_support = internet_addon(0.29, 0.49)
    streaming_tv = internet_addon(0.56, 0.39)
    streaming_movies = internet_addon(0.57, 0.40)

    paperless_billing = np.where(
        internet_service == "No",
        rng.choice(["Yes", "No"], size=n_rows, p=[0.29, 0.71]),
        rng.choice(["Yes", "No"], size=n_rows, p=[0.67, 0.33]),
    )

    payment_method = np.where(
        contract == "Month-to-month",
        rng.choice(
            ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"],
            size=n_rows,
            p=[0.48, 0.23, 0.15, 0.14],
        ),
        rng.choice(
            ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"],
            size=n_rows,
            p=[0.17, 0.22, 0.30, 0.31],
        ),
    )

    # Monthly charges computed realistically from services
    monthly = np.full(n_rows, 14.5)
    monthly += np.where(phone_service == "Yes", 4.5, -4.5)
    monthly += np.where(multiple_lines == "Yes", 5.5, 0.0)
    monthly += np.where(internet_service == "DSL", 22.0, 0.0)
    monthly += np.where(internet_service == "Fiber optic", 43.0, 0.0)
    for addon, price in [
        (online_security, 4.8),
        (online_backup, 4.8),
        (device_protection, 4.8),
        (tech_support, 4.8),
        (streaming_tv, 9.2),
        (streaming_movies, 9.2),
    ]:
        monthly += np.where(addon == "Yes", price, 0.0)
    monthly += rng.normal(0.0, 3.0, size=n_rows)
    monthly = np.round(np.clip(monthly, 18.25, 118.75), 2)

    total_numeric = np.round(np.maximum(tenure, 1) * monthly + rng.normal(0, 12, size=n_rows), 2)
    total_numeric = np.maximum(total_numeric, monthly)
    total_charges_str = np.array([f"{v:.2f}" for v in total_numeric], dtype=object)

    # Introduce 11 blank TotalCharges strings (just like the IBM Telco dataset where tenure == 0)
    blank_indices = np.where(tenure == 0)[0]
    if len(blank_indices) < 11:
        extra = rng.choice(np.arange(n_rows), size=11 - len(blank_indices), replace=False)
        blank_indices = np.unique(np.concatenate([blank_indices, extra]))
    for idx in blank_indices[:11]:
        total_charges_str[idx] = " "
        tenure[idx] = 0

    # Churn probability log-odds calibrated to match ~26.5% overall and contract risks (~42.7%, ~11.2%, ~2.8%)
    logit = np.full(n_rows, -2.25)
    logit += np.where(contract == "Month-to-month", 1.50, 0.0)
    logit += np.where(contract == "One year", 0.15, 0.0)
    logit += np.where(contract == "Two year", -1.45, 0.0)
    logit += np.where(internet_service == "Fiber optic", 0.95, 0.0)
    logit += np.where(internet_service == "No", -0.80, 0.0)
    logit += np.where(tech_support == "No", 0.45, 0.0)
    logit += np.where(online_security == "No", 0.48, 0.0)
    logit += np.where(payment_method == "Electronic check", 0.58, 0.0)
    logit += np.where(paperless_billing == "Yes", 0.30, 0.0)
    logit += np.where(senior == "Yes", 0.28, 0.0)
    logit += np.where(dependents == "Yes", -0.24, 0.0)
    logit += np.where(partner == "Yes", -0.14, 0.0)
    logit += -0.045 * tenure
    logit += 0.014 * (monthly - 64.76)

    probs = 1.0 / (1.0 + np.exp(-logit))
    churn = np.where(rng.random(n_rows) < probs, "Yes", "No")

    df = pd.DataFrame(
        {
            "customerID": customer_ids,
            "gender": gender,
            "SeniorCitizen": senior,
            "Partner": partner,
            "Dependents": dependents,
            "tenure": tenure,
            "PhoneService": phone_service,
            "MultipleLines": multiple_lines,
            "InternetService": internet_service,
            "OnlineSecurity": online_security,
            "OnlineBackup": online_backup,
            "DeviceProtection": device_protection,
            "TechSupport": tech_support,
            "StreamingTV": streaming_tv,
            "StreamingMovies": streaming_movies,
            "Contract": contract,
            "PaperlessBilling": paperless_billing,
            "PaymentMethod": payment_method,
            "MonthlyCharges": monthly,
            "TotalCharges": total_charges_str,
            "Churn": churn,
        }
    )
    df.to_csv(output_path, index=False)
    return output_path


def normalize_raw_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run automated cleaning pipeline: coerce numeric fields, median imputation, normalize SeniorCitizen."""
    cleaned = df.copy()
    stats: dict[str, Any] = {
        "rows_ingested": int(len(cleaned)),
        "coerced_total_charges_missing": 0,
        "median_total_charges_imputed": 0.0,
        "other_missing_imputed": 0,
    }

    if "customerID" not in cleaned.columns:
        cleaned["customerID"] = [f"CUST-{i + 1001}" for i in range(len(cleaned))]

    # Normalize SeniorCitizen (0/1 or No/Yes) into consistent categorical string
    if "SeniorCitizen" in cleaned.columns:
        cleaned["SeniorCitizen"] = cleaned["SeniorCitizen"].apply(
            lambda v: "Yes" if str(v).strip().lower() in {"1", "yes", "true"} else "No"
        )
    else:
        cleaned["SeniorCitizen"] = "No"

    # Coerce numerical columns
    for col in NUMERICAL_FEATURES:
        if col not in cleaned.columns:
            cleaned[col] = np.nan
        before_na = int(cleaned[col].isna().sum())
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
        after_na = int(cleaned[col].isna().sum())
        if col == "TotalCharges":
            stats["coerced_total_charges_missing"] = after_na
        else:
            stats["other_missing_imputed"] += max(0, after_na - before_na)

    # Median imputation for numeric columns
    for col in NUMERICAL_FEATURES:
        median_val = float(cleaned[col].median()) if cleaned[col].notna().any() else 0.0
        if col == "TotalCharges":
            stats["median_total_charges_imputed"] = round(median_val, 2)
        cleaned[col] = cleaned[col].fillna(median_val)

    # Fill missing categorical values with mode / default
    for col in CATEGORICAL_FEATURES:
        if col not in cleaned.columns:
            cleaned[col] = "No"
        else:
            mode_series = cleaned[col].dropna().astype(str)
            fill_val = str(mode_series.mode().iloc[0]) if len(mode_series) > 0 else "No"
            cleaned[col] = cleaned[col].fillna(fill_val).astype(str).str.strip()

    if TARGET_COLUMN in cleaned.columns:
        cleaned[TARGET_COLUMN] = cleaned[TARGET_COLUMN].astype(str).str.strip()

    return cleaned, stats


@dataclass
class RetentionAction:
    title: str
    offer_code: str
    description: str
    estimated_cost: str
    expected_impact: str
    priority: str


def generate_retention_actions(
    record: dict[str, Any],
    churn_probability: float,
    threshold: float = 0.70,
) -> dict[str, Any]:
    """Automated Action Engine: generates targeted retention suggestions based on threshold & attributes."""
    above_threshold = churn_probability >= threshold
    contract = str(record.get("Contract", "Month-to-month"))
    internet = str(record.get("InternetService", "No"))
    tech_support = str(record.get("TechSupport", "No"))
    online_security = str(record.get("OnlineSecurity", "No"))
    payment = str(record.get("PaymentMethod", ""))
    monthly = float(record.get("MonthlyCharges", 0.0))
    tenure = float(record.get("tenure", 0.0))

    actions: list[RetentionAction] = []

    if internet == "Fiber optic" and (monthly >= 70 or churn_probability >= threshold):
        actions.append(
            RetentionAction(
                title="10% Fibre Loyalty Discount",
                offer_code="FIBER-SAVE-10",
                description="Apply an immediate 10% recurring discount on Fiber optic service for 12 months.",
                estimated_cost=f"${round(monthly * 0.10, 2):.2f}/mo",
                expected_impact="-14% to -22% churn risk",
                priority="Critical" if above_threshold else "Recommended",
            )
        )

    if contract == "Month-to-month":
        actions.append(
            RetentionAction(
                title="1-Year Contract Lock-In Offer",
                offer_code="TERM-UPGRADE-1Y",
                description="Incentivize migration from Month-to-month to a One-Year agreement with 1 month waived.",
                estimated_cost=f"${round(monthly / 12, 2):.2f}/mo amortized",
                expected_impact="-24% to -32% churn risk",
                priority="Critical" if above_threshold else "High",
            )
        )

    if internet != "No" and (tech_support == "No" or online_security == "No"):
        actions.append(
            RetentionAction(
                title="Complimentary Care & Security Bundle",
                offer_code="CARE-SHIELD-FREE",
                description="Provision free 24/7 Tech Support and Online Security add-on for 6 months to increase stickiness.",
                estimated_cost="$5.50/mo",
                expected_impact="-9% to -15% churn risk",
                priority="High" if above_threshold else "Medium",
            )
        )

    if payment == "Electronic check":
        actions.append(
            RetentionAction(
                title="Auto-Pay Migration Bonus",
                offer_code="AUTOPAY-CREDIT",
                description="Offer a $5/mo bill credit for 6 months when switching from Electronic Check to automatic payment.",
                estimated_cost="$5.00/mo",
                expected_impact="-6% to -10% churn risk",
                priority="Medium",
            )
        )

    if tenure < 12 and churn_probability >= 0.45:
        actions.append(
            RetentionAction(
                title="Early-Tenure Concierge Check-In",
                offer_code="ONBOARD-VIP",
                description="Schedule proactive account specialist outreach to audit billing clarity and service quality.",
                estimated_cost="Internal CSM touchpoint",
                expected_impact="-8% churn risk",
                priority="High" if above_threshold else "Medium",
            )
        )

    if not actions:
        actions.append(
            RetentionAction(
                title="Standard Loyalty Appreciation",
                offer_code="LOYALTY-MONITOR",
                description="Customer is stable. Continue automated quarterly health monitoring and NPS check-in.",
                estimated_cost="$0.00",
                expected_impact="Maintain baseline stability",
                priority="Low",
            )
        )

    annual_revenue_at_risk = round(monthly * 12 * churn_probability, 2)
    risk_tier = "High" if churn_probability >= threshold else ("Medium" if churn_probability >= 0.40 else "Low")

    return {
        "triggered": above_threshold,
        "threshold": threshold,
        "risk_tier": risk_tier,
        "annual_revenue_at_risk": annual_revenue_at_risk,
        "primary_action": asdict(actions[0]),
        "actions": [asdict(a) for a in actions],
    }


class ChurnPulseEngine:
    """Encapsulates data preparation, Random Forest model, evaluation metrics, and inference."""

    def __init__(self) -> None:
        self.label_encoders: dict[str, LabelEncoder] = {}
        self.scaler: StandardScaler = StandardScaler()
        self.imputer: SimpleImputer = SimpleImputer(strategy="median")
        self.model: RandomForestClassifier | None = None
        self.cleaned_df: pd.DataFrame | None = None
        self.cleaning_stats: dict[str, Any] = {}
        self.metrics: dict[str, Any] = {}
        self.feature_importances: list[dict[str, Any]] = []
        self.baseline_reference: dict[str, Any] = {}
        self.scored_df: pd.DataFrame | None = None
        self.encoding_catalog: dict[str, list[str]] = {}
        self.scaler_summary: list[dict[str, Any]] = []

    def _encode_features(self, df: pd.DataFrame, fit: bool = False) -> np.ndarray:
        encoded_df = pd.DataFrame(index=df.index)
        for col in CATEGORICAL_FEATURES:
            vals = df[col].astype(str)
            if fit:
                le = LabelEncoder()
                encoded_df[col] = le.fit_transform(vals)
                self.label_encoders[col] = le
                self.encoding_catalog[col] = [str(c) for c in le.classes_]
            else:
                le = self.label_encoders[col]
                known = set(le.classes_)
                fallback = le.classes_[0]
                safe_vals = vals.apply(lambda v: v if v in known else fallback)
                encoded_df[col] = le.transform(safe_vals)

        num_matrix = df[NUMERICAL_FEATURES].to_numpy(dtype=float)
        if fit:
            num_matrix = self.imputer.fit_transform(num_matrix)
            scaled_num = self.scaler.fit_transform(num_matrix)
            self.scaler_summary = [
                {
                    "feature": col,
                    "label": FEATURE_LABELS.get(col, col),
                    "mean": round(float(self.scaler.mean_[idx]), 2),
                    "std": round(float(self.scaler.scale_[idx]), 2),
                    "median": round(float(self.imputer.statistics_[idx]), 2),
                }
                for idx, col in enumerate(NUMERICAL_FEATURES)
            ]
        else:
            num_matrix = self.imputer.transform(num_matrix)
            scaled_num = self.scaler.transform(num_matrix)

        for idx, col in enumerate(NUMERICAL_FEATURES):
            encoded_df[col] = scaled_num[:, idx]

        return encoded_df[ALL_FEATURES].to_numpy(dtype=float)

    def train(self, dataset_path: Path = DEFAULT_DATASET_PATH, use_grid_search: bool = False) -> dict[str, Any]:
        if not dataset_path.exists():
            generate_telco_dataset(dataset_path)

        raw_df = pd.read_csv(dataset_path)
        cleaned_df, cleaning_stats = normalize_raw_dataframe(raw_df)
        self.cleaned_df = cleaned_df
        self.cleaning_stats = cleaning_stats

        X = self._encode_features(cleaned_df, fit=True)
        y = (cleaned_df[TARGET_COLUMN].str.lower() == "yes").astype(int).to_numpy()

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.20, random_state=42, stratify=y
        )

        best_params: dict[str, Any] = {
            "n_estimators": 220,
            "max_depth": 10,
            "min_samples_split": 8,
            "min_samples_leaf": 4,
            "random_state": 42,
            "n_jobs": -1,
        }

        if use_grid_search:
            param_grid = {
                "n_estimators": [150, 220],
                "max_depth": [8, 10, 12],
                "min_samples_leaf": [3, 5],
            }
            base_rf = RandomForestClassifier(random_state=42, n_jobs=-1)
            grid = GridSearchCV(base_rf, param_grid, cv=3, scoring="roc_auc", n_jobs=-1)
            grid.fit(X_train, y_train)
            self.model = grid.best_estimator_
            best_params = {**grid.best_params_, "grid_search": True}
        else:
            self.model = RandomForestClassifier(**best_params)
            self.model.fit(X_train, y_train)

        y_pred = self.model.predict(X_test)
        y_prob = self.model.predict_proba(X_test)[:, 1]
        cm = confusion_matrix(y_test, y_pred)

        self.metrics = {
            "accuracy": round(float(accuracy_score(y_test, y_pred)) * 100, 2),
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)) * 100, 2),
            "recall": round(float(recall_score(y_test, y_pred, zero_division=0)) * 100, 2),
            "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)) * 100, 2),
            "roc_auc": round(float(roc_auc_score(y_test, y_prob)) * 100, 2),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "confusion_matrix": {
                "tn": int(cm[0, 0]),
                "fp": int(cm[0, 1]),
                "fn": int(cm[1, 0]),
                "tp": int(cm[1, 1]),
            },
            "hyperparameters": best_params,
        }

        importances = self.model.feature_importances_
        self.feature_importances = sorted(
            [
                {
                    "feature": col,
                    "label": FEATURE_LABELS.get(col, col),
                    "importance": round(float(importances[idx]) * 100, 2),
                }
                for idx, col in enumerate(ALL_FEATURES)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )

        # Build population baseline reference (modes for categoricals, medians for numericals)
        ref: dict[str, Any] = {}
        for col in CATEGORICAL_FEATURES:
            ref[col] = str(cleaned_df[col].mode().iloc[0])
        for col in NUMERICAL_FEATURES:
            ref[col] = float(cleaned_df[col].median())
        self.baseline_reference = ref

        # Pre-score all customers in the dataset for fast interactive browsing
        all_probs = self.model.predict_proba(X)[:, 1]
        scored = cleaned_df.copy()
        scored["churn_probability"] = np.round(all_probs, 4)
        self.scored_df = scored

        self.save_bundle()
        return self.metrics

    def save_bundle(self, path: Path = MODEL_BUNDLE_PATH) -> None:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "label_encoders": self.label_encoders,
                "scaler": self.scaler,
                "imputer": self.imputer,
                "model": self.model,
                "cleaning_stats": self.cleaning_stats,
                "metrics": self.metrics,
                "feature_importances": self.feature_importances,
                "baseline_reference": self.baseline_reference,
                "encoding_catalog": self.encoding_catalog,
                "scaler_summary": self.scaler_summary,
            },
            path,
        )

    def load_or_train(self) -> None:
        if not DEFAULT_DATASET_PATH.exists():
            generate_telco_dataset(DEFAULT_DATASET_PATH)

        if MODEL_BUNDLE_PATH.exists():
            bundle = joblib.load(MODEL_BUNDLE_PATH)
            self.label_encoders = bundle["label_encoders"]
            self.scaler = bundle["scaler"]
            self.imputer = bundle["imputer"]
            self.model = bundle["model"]
            self.cleaning_stats = bundle["cleaning_stats"]
            self.metrics = bundle["metrics"]
            self.feature_importances = bundle["feature_importances"]
            self.baseline_reference = bundle["baseline_reference"]
            self.encoding_catalog = bundle["encoding_catalog"]
            self.scaler_summary = bundle["scaler_summary"]

            raw_df = pd.read_csv(DEFAULT_DATASET_PATH)
            cleaned_df, _ = normalize_raw_dataframe(raw_df)
            self.cleaned_df = cleaned_df
            X = self._encode_features(cleaned_df, fit=False)
            all_probs = self.model.predict_proba(X)[:, 1]
            scored = cleaned_df.copy()
            scored["churn_probability"] = np.round(all_probs, 4)
            self.scored_df = scored
        else:
            self.train(DEFAULT_DATASET_PATH, use_grid_search=False)

    def predict_single(self, payload: dict[str, Any], threshold: float = 0.70) -> dict[str, Any]:
        assert self.model is not None
        merged = {**self.baseline_reference, **payload}
        row_df = pd.DataFrame([merged])
        cleaned_row, _ = normalize_raw_dataframe(row_df)
        X_row = self._encode_features(cleaned_row, fit=False)
        prob = float(self.model.predict_proba(X_row)[0, 1])

        # Compute local feature impacts by single-feature perturbation toward neutral baseline
        impacts = self._compute_feature_impacts(cleaned_row.iloc[0].to_dict(), prob)
        action_plan = generate_retention_actions(cleaned_row.iloc[0].to_dict(), prob, threshold=threshold)

        return {
            "customer": self._serialize_customer_record(cleaned_row.iloc[0].to_dict(), prob, threshold),
            "churn_probability": round(prob, 4),
            "churn_percent": round(prob * 100, 1),
            "prediction": "Churn" if prob >= 0.50 else "Retain",
            "feature_impacts": impacts,
            "action_plan": action_plan,
        }

    def _compute_feature_impacts(self, record: dict[str, Any], base_prob: float) -> list[dict[str, Any]]:
        """Sensitivity-based per-customer explanation: compares customer value vs neutral population baseline."""
        assert self.model is not None
        candidate_rows = []
        feature_names = []

        for feat in ALL_FEATURES:
            perturbed = dict(record)
            baseline_val = self.baseline_reference[feat]
            if str(perturbed.get(feat)) == str(baseline_val):
                continue
            perturbed[feat] = baseline_val
            candidate_rows.append(perturbed)
            feature_names.append(feat)

        impacts: list[dict[str, Any]] = []
        if candidate_rows:
            pert_df = pd.DataFrame(candidate_rows)
            cleaned_pert, _ = normalize_raw_dataframe(pert_df)
            X_pert = self._encode_features(cleaned_pert, fit=False)
            pert_probs = self.model.predict_proba(X_pert)[:, 1]

            for feat, pert_prob in zip(feature_names, pert_probs):
                delta = float(base_prob - pert_prob)
                if abs(delta) < 0.002:
                    continue
                val = record.get(feat)
                if feat in ("MonthlyCharges", "TotalCharges"):
                    display_val = f"${float(val):,.2f}"
                elif feat == "tenure":
                    display_val = f"{int(float(val))} mo"
                else:
                    display_val = str(val)
                impacts.append(
                    {
                        "feature": feat,
                        "label": FEATURE_LABELS.get(feat, feat),
                        "value": display_val,
                        "impact": round(delta * 100, 2),
                        "direction": "increases_risk" if delta > 0 else "reduces_risk",
                    }
                )

        impacts.sort(key=lambda x: abs(x["impact"]), reverse=True)
        return impacts[:8]

    def _serialize_customer_record(self, row: dict[str, Any], prob: float, threshold: float = 0.70) -> dict[str, Any]:
        risk_tier = "High" if prob >= threshold else ("Medium" if prob >= 0.40 else "Low")
        return {
            "customerID": str(row.get("customerID", "CUSTOM")),
            "gender": str(row.get("gender")),
            "SeniorCitizen": str(row.get("SeniorCitizen")),
            "Partner": str(row.get("Partner")),
            "Dependents": str(row.get("Dependents")),
            "tenure": int(float(row.get("tenure", 0))),
            "PhoneService": str(row.get("PhoneService")),
            "MultipleLines": str(row.get("MultipleLines")),
            "InternetService": str(row.get("InternetService")),
            "OnlineSecurity": str(row.get("OnlineSecurity")),
            "OnlineBackup": str(row.get("OnlineBackup")),
            "DeviceProtection": str(row.get("DeviceProtection")),
            "TechSupport": str(row.get("TechSupport")),
            "StreamingTV": str(row.get("StreamingTV")),
            "StreamingMovies": str(row.get("StreamingMovies")),
            "Contract": str(row.get("Contract")),
            "PaperlessBilling": str(row.get("PaperlessBilling")),
            "PaymentMethod": str(row.get("PaymentMethod")),
            "MonthlyCharges": round(float(row.get("MonthlyCharges", 0.0)), 2),
            "TotalCharges": round(float(row.get("TotalCharges", 0.0)), 2),
            "actual_churn": str(row.get("Churn", "Unknown")),
            "churn_probability": round(prob, 4),
            "churn_percent": round(prob * 100, 1),
            "risk_tier": risk_tier,
        }

    def get_overview(self, threshold: float = 0.70) -> dict[str, Any]:
        assert self.scored_df is not None
        df = self.scored_df

        total_customers = int(len(df))
        actual_churn_rate = round(float((df[TARGET_COLUMN].str.lower() == "yes").mean()) * 100, 1)
        avg_monthly = round(float(df["MonthlyCharges"].mean()), 2)
        high_risk_mask = df["churn_probability"] >= threshold
        high_risk_count = int(high_risk_mask.sum())
        medium_risk_count = int(((df["churn_probability"] >= 0.40) & (df["churn_probability"] < threshold)).sum())
        low_risk_count = int((df["churn_probability"] < 0.40).sum())
        monthly_revenue_at_risk = round(float(df.loc[high_risk_mask, "MonthlyCharges"].sum()), 2)

        # Contract risk breakdown
        contract_order = ["Month-to-month", "One year", "Two year"]
        contract_breakdown = []
        for contract_name in contract_order:
            sub = df[df["Contract"] == contract_name]
            if len(sub) == 0:
                continue
            churn_pct = round(float((sub[TARGET_COLUMN].str.lower() == "yes").mean()) * 100, 1)
            avg_pred = round(float(sub["churn_probability"].mean()) * 100, 1)
            risk_label = "High" if churn_pct >= 30 else ("Low" if churn_pct >= 8 else "Minimal")
            contract_breakdown.append(
                {
                    "contract": contract_name,
                    "customers": int(len(sub)),
                    "churn_rate": churn_pct,
                    "predicted_risk": avg_pred,
                    "risk_label": risk_label,
                }
            )

        # Probability distribution histogram (10 bins: 0-10% ... 90-100%)
        probs_pct = df["churn_probability"].to_numpy() * 100
        hist_counts, _ = np.histogram(probs_pct, bins=np.linspace(0, 100, 11))
        risk_distribution = [
            {"range": f"{i * 10}-{(i + 1) * 10}%", "count": int(hist_counts[i])}
            for i in range(10)
        ]

        # Tenure band churn analysis
        tenure_bands = [
            ("0-12m", 0, 12),
            ("13-24m", 13, 24),
            ("25-48m", 25, 48),
            ("49-72m", 49, 72),
        ]
        tenure_analysis = []
        for label, lo, hi in tenure_bands:
            sub = df[(df["tenure"] >= lo) & (df["tenure"] <= hi)]
            tenure_analysis.append(
                {
                    "band": label,
                    "customers": int(len(sub)),
                    "churn_rate": round(float((sub[TARGET_COLUMN].str.lower() == "yes").mean()) * 100, 1)
                    if len(sub)
                    else 0.0,
                }
            )

        return {
            "kpis": {
                "total_customers": total_customers,
                "overall_churn_rate": actual_churn_rate,
                "model_accuracy": self.metrics["accuracy"],
                "avg_monthly_charge": avg_monthly,
                "high_risk_count": high_risk_count,
                "medium_risk_count": medium_risk_count,
                "low_risk_count": low_risk_count,
                "monthly_revenue_at_risk": monthly_revenue_at_risk,
                "threshold_percent": round(threshold * 100),
            },
            "contract_breakdown": contract_breakdown,
            "risk_distribution": risk_distribution,
            "tenure_analysis": tenure_analysis,
            "model_metrics": self.metrics,
            "feature_importances": self.feature_importances,
            "cleaning_stats": self.cleaning_stats,
            "encoding_catalog": self.encoding_catalog,
            "scaler_summary": self.scaler_summary,
        }

    def list_customers(
        self,
        search: str = "",
        risk_tier: str = "all",
        contract: str = "all",
        sort_by: str = "churn_desc",
        page: int = 1,
        page_size: int = 15,
        threshold: float = 0.70,
    ) -> dict[str, Any]:
        assert self.scored_df is not None
        df = self.scored_df

        if search:
            q = search.strip().lower()
            mask = (
                df["customerID"].str.lower().str.contains(q, na=False)
                | df["InternetService"].str.lower().str.contains(q, na=False)
                | df["PaymentMethod"].str.lower().str.contains(q, na=False)
            )
            df = df[mask]

        if contract and contract.lower() != "all":
            df = df[df["Contract"].str.lower() == contract.lower()]

        if risk_tier.lower() == "high":
            df = df[df["churn_probability"] >= threshold]
        elif risk_tier.lower() == "medium":
            df = df[(df["churn_probability"] >= 0.40) & (df["churn_probability"] < threshold)]
        elif risk_tier.lower() == "low":
            df = df[df["churn_probability"] < 0.40]

        if sort_by == "churn_asc":
            df = df.sort_values("churn_probability", ascending=True)
        elif sort_by == "charges_desc":
            df = df.sort_values("MonthlyCharges", ascending=False)
        elif sort_by == "tenure_asc":
            df = df.sort_values("tenure", ascending=True)
        else:
            df = df.sort_values("churn_probability", ascending=False)

        total = int(len(df))
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(page, total_pages))
        start = (page - 1) * page_size
        slice_df = df.iloc[start : start + page_size]

        items = []
        for row in slice_df.to_dict(orient="records"):
            prob = float(row["churn_probability"])
            item = self._serialize_customer_record(row, prob, threshold)
            plan = generate_retention_actions(row, prob, threshold=threshold)
            item["primary_action"] = plan["primary_action"]["title"]
            item["offer_code"] = plan["primary_action"]["offer_code"]
            item["action_triggered"] = plan["triggered"]
            items.append(item)

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def get_customer_detail(self, customer_id: str, threshold: float = 0.70) -> dict[str, Any] | None:
        assert self.scored_df is not None
        matches = self.scored_df[self.scored_df["customerID"] == customer_id]
        if matches.empty:
            return None
        row = matches.iloc[0].to_dict()
        prob = float(row["churn_probability"])
        impacts = self._compute_feature_impacts(row, prob)
        action_plan = generate_retention_actions(row, prob, threshold=threshold)
        return {
            "customer": self._serialize_customer_record(row, prob, threshold),
            "feature_impacts": impacts,
            "action_plan": action_plan,
        }

    def score_batch_csv(self, csv_text: str, threshold: float = 0.70) -> dict[str, Any]:
        assert self.model is not None
        raw_df = pd.read_csv(io.StringIO(csv_text))
        cleaned_df, clean_stats = normalize_raw_dataframe(raw_df)
        X = self._encode_features(cleaned_df, fit=False)
        probs = self.model.predict_proba(X)[:, 1]

        results = []
        for row, prob in zip(cleaned_df.to_dict(orient="records"), probs):
            prob_f = float(prob)
            serialized = self._serialize_customer_record(row, prob_f, threshold)
            plan = generate_retention_actions(row, prob_f, threshold=threshold)
            serialized["primary_action"] = plan["primary_action"]["title"]
            serialized["offer_code"] = plan["primary_action"]["offer_code"]
            serialized["action_triggered"] = plan["triggered"]
            serialized["annual_revenue_at_risk"] = plan["annual_revenue_at_risk"]
            results.append(serialized)

        results.sort(key=lambda r: r["churn_probability"], reverse=True)
        high_count = sum(1 for r in results if r["risk_tier"] == "High")
        med_count = sum(1 for r in results if r["risk_tier"] == "Medium")
        low_count = sum(1 for r in results if r["risk_tier"] == "Low")
        avg_prob = round(float(np.mean(probs)) * 100, 1) if len(probs) else 0.0
        rev_at_risk = round(sum(r["MonthlyCharges"] for r in results if r["risk_tier"] == "High"), 2)

        return {
            "cleaning_stats": clean_stats,
            "summary": {
                "total_scored": len(results),
                "high_risk": high_count,
                "medium_risk": med_count,
                "low_risk": low_count,
                "avg_churn_risk_percent": avg_prob,
                "monthly_revenue_at_risk": rev_at_risk,
            },
            "results": results,
        }

    def export_retention_report_csv(self, threshold: float = 0.70, limit: int = 500) -> str:
        assert self.scored_df is not None
        at_risk = self.scored_df[self.scored_df["churn_probability"] >= threshold].sort_values(
            "churn_probability", ascending=False
        )
        if at_risk.empty:
            at_risk = self.scored_df.sort_values("churn_probability", ascending=False).head(100)
        else:
            at_risk = at_risk.head(limit)

        rows = []
        for row in at_risk.to_dict(orient="records"):
            prob = float(row["churn_probability"])
            plan = generate_retention_actions(row, prob, threshold=threshold)
            rows.append(
                {
                    "customerID": row["customerID"],
                    "Contract": row["Contract"],
                    "tenure": int(row["tenure"]),
                    "InternetService": row["InternetService"],
                    "MonthlyCharges": round(float(row["MonthlyCharges"]), 2),
                    "ChurnProbabilityPct": round(prob * 100, 1),
                    "RiskTier": plan["risk_tier"],
                    "AnnualRevenueAtRisk": plan["annual_revenue_at_risk"],
                    "RecommendedAction": plan["primary_action"]["title"],
                    "OfferCode": plan["primary_action"]["offer_code"],
                    "ExpectedImpact": plan["primary_action"]["expected_impact"],
                }
            )

        out = io.StringIO()
        pd.DataFrame(rows).to_csv(out, index=False)
        return out.getvalue()
