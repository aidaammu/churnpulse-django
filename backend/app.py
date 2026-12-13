"""ChurnPulse AI - Flask REST API & Static Frontend Host.

Exposes endpoints for:
- /api/health
- /api/overview
- /api/customers
- /api/customers/<customer_id>
- /api/predict
- /api/simulate
- /api/batch-score
- /api/batch-sample
- /api/retrain
- /api/export/retention-report
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory

from backend.ml_pipeline import ChurnPulseEngine, DEFAULT_DATASET_PATH, ALL_FEATURES

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
engine = ChurnPulseEngine()
engine.load_or_train()


@app.after_request
def add_cors_headers(response: Response) -> Response:
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


def _parse_threshold(raw_value: Any, default: float = 0.70) -> float:
    try:
        val = float(raw_value)
    except (TypeError, ValueError):
        return default
    if val > 1.0:
        val = val / 100.0
    return max(0.05, min(0.95, val))


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path: str) -> Any:
    if path.startswith("api/"):
        return jsonify({"error": "Endpoint not found"}), 404
    target = FRONTEND_DIR / path
    if path and target.exists() and target.is_file():
        return send_from_directory(FRONTEND_DIR, path)
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return send_from_directory(FRONTEND_DIR, "index.html")
    return jsonify({"message": "ChurnPulse AI API is running. Frontend assets not found."}), 200


@app.get("/api/health")
def health() -> Response:
    return jsonify(
        {
            "status": "ok",
            "service": "ChurnPulse AI",
            "model_loaded": engine.model is not None,
            "total_records": int(len(engine.scored_df)) if engine.scored_df is not None else 0,
            "features_count": len(ALL_FEATURES),
        }
    )


@app.get("/api/overview")
def overview() -> Response:
    threshold = _parse_threshold(request.args.get("threshold"), 0.70)
    return jsonify(engine.get_overview(threshold=threshold))


@app.get("/api/customers")
def list_customers() -> Response:
    search = request.args.get("search", "")
    risk_tier = request.args.get("risk_tier", "all")
    contract = request.args.get("contract", "all")
    sort_by = request.args.get("sort_by", "churn_desc")
    threshold = _parse_threshold(request.args.get("threshold"), 0.70)
    try:
        page = int(request.args.get("page", 1))
        page_size = min(100, max(5, int(request.args.get("page_size", 15))))
    except ValueError:
        page, page_size = 1, 15

    return jsonify(
        engine.list_customers(
            search=search,
            risk_tier=risk_tier,
            contract=contract,
            sort_by=sort_by,
            page=page,
            page_size=page_size,
            threshold=threshold,
        )
    )


@app.get("/api/customers/<customer_id>")
def customer_detail(customer_id: str) -> Any:
    threshold = _parse_threshold(request.args.get("threshold"), 0.70)
    detail = engine.get_customer_detail(customer_id, threshold=threshold)
    if detail is None:
        return jsonify({"error": f"Customer '{customer_id}' not found"}), 404
    return jsonify(detail)


@app.post("/api/predict")
def predict() -> Any:
    payload = request.get_json(silent=True) or {}
    threshold = _parse_threshold(payload.pop("threshold", request.args.get("threshold")), 0.70)
    try:
        result = engine.predict_single(payload, threshold=threshold)
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/simulate")
def simulate() -> Any:
    payload = request.get_json(silent=True) or {}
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

    # Recompute TotalCharges proportionally if MonthlyCharges or tenure changed and TotalCharges wasn't manually pinned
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

    return jsonify(
        {
            "baseline": baseline_result,
            "simulated": simulated_result,
            "delta_percent": delta_pct,
            "risk_reduced": delta_pct < 0,
        }
    )


@app.post("/api/batch-score")
def batch_score() -> Any:
    threshold = _parse_threshold(request.form.get("threshold") or request.args.get("threshold"), 0.70)
    csv_text = ""

    if "file" in request.files:
        uploaded = request.files["file"]
        csv_text = uploaded.read().decode("utf-8-sig", errors="replace")
    else:
        body = request.get_json(silent=True) or {}
        if "threshold" in body:
            threshold = _parse_threshold(body["threshold"], threshold)
        csv_text = str(body.get("csv_text", ""))

    if not csv_text.strip():
        return jsonify({"error": "No CSV content provided"}), 400

    try:
        scored = engine.score_batch_csv(csv_text, threshold=threshold)
        return jsonify(scored)
    except Exception as exc:
        return jsonify({"error": f"Failed to parse or score CSV: {exc}"}), 400


@app.get("/api/batch-sample")
def batch_sample() -> Response:
    assert engine.cleaned_df is not None
    sample_df = engine.cleaned_df.drop(columns=["Churn"], errors="ignore").sample(n=min(25, len(engine.cleaned_df)), random_state=7)
    csv_data = sample_df.to_csv(index=False)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=churnpulse_sample_batch.csv"},
    )


@app.get("/api/export/retention-report")
def export_retention_report() -> Response:
    threshold = _parse_threshold(request.args.get("threshold"), 0.70)
    csv_data = engine.export_retention_report_csv(threshold=threshold)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=churnpulse_retention_report.csv"},
    )


@app.post("/api/retrain")
def retrain() -> Any:
    body = request.get_json(silent=True) or {}
    use_grid_search = bool(body.get("use_grid_search", False))
    metrics = engine.train(DEFAULT_DATASET_PATH, use_grid_search=use_grid_search)
    return jsonify(
        {
            "status": "retrained",
            "grid_search": use_grid_search,
            "metrics": metrics,
            "cleaning_stats": engine.cleaning_stats,
        }
    )


def main() -> None:
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
