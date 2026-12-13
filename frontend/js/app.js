import { api } from "./api.js";
import {
  escapeHtml,
  renderContractChart,
  renderFeatureImportanceBars,
  renderFeatureImpacts,
  renderRiskGauge,
  renderRiskHistogram,
  riskTierClass,
} from "./charts.js";

const VIEW_META = {
  overview: {
    title: "Executive Overview",
    subtitle: "Real-time Telco Customer Churn intelligence powered by Random Forest Classification",
  },
  customers: {
    title: "Customer Risk Explorer & Inspector",
    subtitle: "Inspect per-customer feature drivers and automated retention action plans",
  },
  simulator: {
    title: "Dynamic What-If Simulator",
    subtitle: "Test contract upgrades, fibre discounts, and care add-ons before outreach",
  },
  pipeline: {
    title: "Model & Data Cleaning Pipeline",
    subtitle: "Automated coercion, median imputation, 16-feature LabelEncoding, and 80/20 Random Forest evaluation",
  },
  batch: {
    title: "Batch CSV Scoring & REST API",
    subtitle: "Bulk score customer datasets and integrate programmatically with CRM workflows",
  },
};

const state = {
  activeView: "overview",
  thresholdPct: 70,
  overviewData: null,
  customerPage: 1,
  selectedCustomerId: null,
  simBaselineRecord: null,
  lastBatchResult: null,
};

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function setActiveView(viewName) {
  state.activeView = viewName;
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
  const meta = VIEW_META[viewName] || VIEW_META.overview;
  document.getElementById("page-title").textContent = meta.title;
  document.getElementById("page-subtitle").textContent = meta.subtitle;

  if (viewName === "customers") loadCustomers();
  if (viewName === "simulator" && !state.simBaselineRecord) loadRandomHighRiskIntoSim();
}

/* ---------------- OVERVIEW VIEW ---------------- */
async function loadOverview() {
  const data = await api.getOverview(state.thresholdPct);
  state.overviewData = data;
  renderOverview(data);
  renderPipeline(data);
}

function renderOverview(data) {
  const k = data.kpis;
  const kpiGrid = document.getElementById("kpi-grid");
  kpiGrid.innerHTML = `
    <div class="kpi-card" style="--kpi-accent: #38bdf8">
      <div class="kpi-label">Total Customers</div>
      <div class="kpi-value">${k.total_customers.toLocaleString()}</div>
      <div class="kpi-meta">Telco Customer Churn dataset</div>
    </div>
    <div class="kpi-card" style="--kpi-accent: #f43f5e">
      <div class="kpi-label">Overall Churn Rate</div>
      <div class="kpi-value">${k.overall_churn_rate}%</div>
      <div class="kpi-meta">${k.high_risk_count.toLocaleString()} flagged &ge; ${k.threshold_percent}% risk</div>
    </div>
    <div class="kpi-card" style="--kpi-accent: #10b981">
      <div class="kpi-label">Model Accuracy</div>
      <div class="kpi-value">${k.model_accuracy}%</div>
      <div class="kpi-meta">ROC-AUC ${data.model_metrics.roc_auc}% (Random Forest)</div>
    </div>
    <div class="kpi-card" style="--kpi-accent: #f59e0b">
      <div class="kpi-label">Avg Monthly Charge</div>
      <div class="kpi-value">$${k.avg_monthly_charge.toFixed(2)}</div>
      <div class="kpi-meta">$${k.monthly_revenue_at_risk.toLocaleString()} /mo in high-risk tier</div>
    </div>
  `;

  document.getElementById("dist-threshold-badge").textContent = `Threshold: ${k.threshold_percent}%`;
  renderContractChart(document.getElementById("contract-risk-chart"), data.contract_breakdown);
  renderRiskHistogram(document.getElementById("risk-histogram-chart"), data.risk_distribution, k.threshold_percent);
  renderFeatureImportanceBars(document.getElementById("overview-feature-importance"), data.feature_importances, 7);

  document.getElementById("contract-risk-table").innerHTML = `
    <table class="data-table">
      <thead>
        <tr><th>Contract Type</th><th>Accounts</th><th>Historical Churn</th><th>Risk Label</th></tr>
      </thead>
      <tbody>
        ${data.contract_breakdown
          .map(
            (c) => `
          <tr>
            <td><strong>${escapeHtml(c.contract)}</strong></td>
            <td>${c.customers.toLocaleString()}</td>
            <td>${c.churn_rate}%</td>
            <td><span class="risk-pill ${riskTierClass(c.risk_label === "Minimal" ? "Low" : c.risk_label)}">${escapeHtml(c.risk_label)}</span></td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;

  loadOverviewWatchlist();
}

async function loadOverviewWatchlist() {
  const res = await api.listCustomers({
    risk_tier: "high",
    sort_by: "churn_desc",
    page: 1,
    page_size: 5,
    threshold: state.thresholdPct,
  });

  const container = document.getElementById("overview-watchlist");
  if (!res.items.length) {
    container.innerHTML = `<p class="muted">No customers exceed the ${state.thresholdPct}% risk threshold.</p>`;
    return;
  }

  container.innerHTML = `
    <table class="data-table">
      <thead>
        <tr><th>Customer</th><th>Contract</th><th>Risk</th><th>Recommended Action</th></tr>
      </thead>
      <tbody>
        ${res.items
          .map(
            (c) => `
          <tr class="clickable" data-inspect-id="${escapeHtml(c.customerID)}">
            <td><strong>${escapeHtml(c.customerID)}</strong><br><span class="muted">$${c.MonthlyCharges.toFixed(2)}/mo · ${c.tenure}m</span></td>
            <td>${escapeHtml(c.Contract)}</td>
            <td><span class="risk-pill risk-high">${c.churn_percent}%</span></td>
            <td>${escapeHtml(c.primary_action)}</td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;

  container.querySelectorAll("[data-inspect-id]").forEach((row) => {
    row.addEventListener("click", () => {
      state.selectedCustomerId = row.dataset.inspectId;
      setActiveView("customers");
    });
  });
}

/* ---------------- CUSTOMER EXPLORER & INSPECTOR ---------------- */
async function loadCustomers() {
  const params = {
    search: document.getElementById("customer-search").value.trim(),
    risk_tier: document.getElementById("filter-risk").value,
    contract: document.getElementById("filter-contract").value,
    sort_by: document.getElementById("filter-sort").value,
    page: state.customerPage,
    page_size: 12,
    threshold: state.thresholdPct,
  };

  const data = await api.listCustomers(params);
  const tbody = document.getElementById("customers-tbody");

  if (!data.items.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted" style="text-align:center;padding:24px;">No matching customers found.</td></tr>`;
  } else {
    if (!state.selectedCustomerId || !data.items.some((i) => i.customerID === state.selectedCustomerId)) {
      if (!state.selectedCustomerId) {
        state.selectedCustomerId = data.items[0].customerID;
      }
    }
    tbody.innerHTML = data.items
      .map(
        (c) => `
      <tr class="clickable ${c.customerID === state.selectedCustomerId ? "selected" : ""}" data-cid="${escapeHtml(c.customerID)}">
        <td><strong>${escapeHtml(c.customerID)}</strong><br><span class="muted">${escapeHtml(c.InternetService)}</span></td>
        <td>${escapeHtml(c.Contract)}</td>
        <td>${c.tenure} mo</td>
        <td>$${c.MonthlyCharges.toFixed(2)}</td>
        <td><span class="risk-pill ${riskTierClass(c.risk_tier)}">${c.churn_percent}% · ${escapeHtml(c.risk_tier)}</span></td>
        <td><span class="action-code">${escapeHtml(c.offer_code)}</span></td>
      </tr>
    `
      )
      .join("");

    tbody.querySelectorAll("tr[data-cid]").forEach((row) => {
      row.addEventListener("click", () => {
        state.selectedCustomerId = row.dataset.cid;
        tbody.querySelectorAll("tr").forEach((r) => r.classList.remove("selected"));
        row.classList.add("selected");
        inspectCustomer(row.dataset.cid);
      });
    });
  }

  document.getElementById("pagination-info").textContent =
    `Page ${data.page} of ${data.total_pages} (${data.total.toLocaleString()} accounts)`;
  document.getElementById("prev-page").disabled = data.page <= 1;
  document.getElementById("next-page").disabled = data.page >= data.total_pages;

  if (state.selectedCustomerId) {
    inspectCustomer(state.selectedCustomerId);
  }
}

function renderActionCards(container, actionPlan) {
  container.innerHTML = actionPlan.actions
    .map(
      (a, idx) => `
    <div class="action-card ${actionPlan.triggered && idx === 0 ? "critical" : ""}">
      <div class="action-card-head">
        <strong>${escapeHtml(a.title)}</strong>
        <span class="action-code">${escapeHtml(a.offer_code)}</span>
      </div>
      <p class="muted" style="color:#cbd5e1">${escapeHtml(a.description)}</p>
      <div class="action-meta">
        <span>Impact: <strong>${escapeHtml(a.expected_impact)}</strong></span>
        <span>Cost: <strong>${escapeHtml(a.estimated_cost)}</strong></span>
      </div>
    </div>
  `
    )
    .join("");
}

async function inspectCustomer(customerId) {
  const panel = document.getElementById("inspector-panel");
  try {
    const detail = await api.getCustomerDetail(customerId, state.thresholdPct);
    const c = detail.customer;
    const plan = detail.action_plan;

    panel.innerHTML = `
      <div class="inspector-top">
        <div>
          <div class="muted">Customer Profile</div>
          <h2 style="font-size:18px">${escapeHtml(c.customerID)}</h2>
        </div>
        <button class="btn btn-primary btn-sm" id="send-to-sim-btn">Simulate What-If</button>
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
        <div id="inspector-gauge"></div>
        <div class="spec-grid" style="flex:1">
          <div class="spec-item"><span>Contract</span><strong>${escapeHtml(c.Contract)}</strong></div>
          <div class="spec-item"><span>Tenure</span><strong>${c.tenure} months</strong></div>
          <div class="spec-item"><span>Monthly</span><strong>$${c.MonthlyCharges.toFixed(2)}</strong></div>
          <div class="spec-item"><span>Internet</span><strong>${escapeHtml(c.InternetService)}</strong></div>
        </div>
      </div>

      <div>
        <h3 style="font-size:13.5px;margin-bottom:8px;">Feature Impact Inspector</h3>
        <div id="inspector-impacts"></div>
      </div>

      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3 style="font-size:13.5px;">Automated Action Engine</h3>
          <span class="risk-pill ${riskTierClass(plan.risk_tier)}">
            ${plan.triggered ? "Threshold Triggered" : "Monitoring"}
          </span>
        </div>
        <div id="inspector-actions"></div>
      </div>
    `;

    renderRiskGauge(document.getElementById("inspector-gauge"), c.churn_percent, state.thresholdPct, `${c.risk_tier} Risk`);
    renderFeatureImpacts(document.getElementById("inspector-impacts"), detail.feature_impacts);
    renderActionCards(document.getElementById("inspector-actions"), plan);

    document.getElementById("send-to-sim-btn").addEventListener("click", () => {
      loadCustomerIntoSimulator(c);
      setActiveView("simulator");
    });
  } catch (err) {
    panel.innerHTML = `<div class="inspector-empty">${escapeHtml(err.message)}</div>`;
  }
}

/* ---------------- DYNAMIC WHAT-IF SIMULATOR ---------------- */
function setFormFromRecord(rec) {
  document.getElementById("sim-customer-id-input").value = rec.customerID || "";
  document.getElementById("sim-contract").value = rec.Contract || "Month-to-month";
  document.getElementById("sim-internet").value = rec.InternetService || "Fiber optic";
  document.getElementById("sim-monthly").value = Number(rec.MonthlyCharges || 85).toFixed(1);
  document.getElementById("sim-monthly-val").textContent = `$${Number(rec.MonthlyCharges || 85).toFixed(2)}`;
  document.getElementById("sim-tenure").value = Number(rec.tenure ?? 6);
  document.getElementById("sim-tenure-val").textContent = `${Number(rec.tenure ?? 6)} mo`;
  document.getElementById("sim-techsupport").value = rec.TechSupport || "No";
  document.getElementById("sim-security").value = rec.OnlineSecurity || "No";
  document.getElementById("sim-payment").value = rec.PaymentMethod || "Electronic check";
  document.getElementById("sim-paperless").value = rec.PaperlessBilling || "Yes";
}

function loadCustomerIntoSimulator(record) {
  state.simBaselineRecord = { ...record };
  setFormFromRecord(record);
  runSimulation();
}

async function loadRandomHighRiskIntoSim() {
  const res = await api.listCustomers({
    risk_tier: "high",
    sort_by: "churn_desc",
    page: 1,
    page_size: 25,
    threshold: state.thresholdPct,
  });
  const pool = res.items;
  if (pool.length) {
    const pick = pool[Math.floor(Math.random() * pool.length)];
    loadCustomerIntoSimulator(pick);
  }
}

function readSimOverrides() {
  return {
    Contract: document.getElementById("sim-contract").value,
    InternetService: document.getElementById("sim-internet").value,
    MonthlyCharges: parseFloat(document.getElementById("sim-monthly").value),
    tenure: parseInt(document.getElementById("sim-tenure").value, 10),
    TechSupport: document.getElementById("sim-techsupport").value,
    OnlineSecurity: document.getElementById("sim-security").value,
    PaymentMethod: document.getElementById("sim-payment").value,
    PaperlessBilling: document.getElementById("sim-paperless").value,
  };
}

async function runSimulation() {
  if (!state.simBaselineRecord) return;
  const overrides = readSimOverrides();
  const res = await api.simulate({
    customerID: state.simBaselineRecord.customerID,
    baseline: state.simBaselineRecord,
    overrides,
    threshold: state.thresholdPct,
  });

  const base = res.baseline;
  const sim = res.simulated;

  document.getElementById("sim-account-summary").textContent =
    `Account ${base.customer.customerID} · Baseline $${base.customer.MonthlyCharges.toFixed(2)}/mo vs Simulated $${sim.customer.MonthlyCharges.toFixed(2)}/mo`;

  renderRiskGauge(document.getElementById("sim-baseline-gauge"), base.churn_percent, state.thresholdPct, "Baseline");
  renderRiskGauge(document.getElementById("sim-result-gauge"), sim.churn_percent, state.thresholdPct, "Simulated");

  const deltaBadge = document.getElementById("sim-delta-badge");
  const d = res.delta_percent;
  deltaBadge.textContent = `${d > 0 ? "+" : ""}${d.toFixed(1)}% Risk Change`;
  deltaBadge.className = `delta-badge ${d < -0.2 ? "reduced" : d > 0.2 ? "increased" : "neutral"}`;

  renderFeatureImpacts(document.getElementById("sim-feature-impacts"), sim.feature_impacts);
  renderActionCards(document.getElementById("sim-action-plan"), sim.action_plan);
}

/* ---------------- PIPELINE & EVALUATION VIEW ---------------- */
function renderPipeline(data) {
  const m = data.model_metrics;
  const cm = m.confusion_matrix;
  const clean = data.cleaning_stats;

  document.getElementById("pipeline-metrics-grid").innerHTML = `
    <div class="kpi-card" style="--kpi-accent:#10b981">
      <div class="kpi-label">Accuracy</div>
      <div class="kpi-value">${m.accuracy}%</div>
      <div class="kpi-meta">${m.test_samples.toLocaleString()} test / ${m.train_samples.toLocaleString()} train (20/80)</div>
    </div>
    <div class="kpi-card" style="--kpi-accent:#38bdf8">
      <div class="kpi-label">ROC-AUC</div>
      <div class="kpi-value">${m.roc_auc}%</div>
      <div class="kpi-meta">${m.hyperparameters.n_estimators} trees · max_depth=${m.hyperparameters.max_depth}</div>
    </div>
    <div class="kpi-card" style="--kpi-accent:#f59e0b">
      <div class="kpi-label">Precision / Recall</div>
      <div class="kpi-value">${m.precision}% / ${m.recall}%</div>
      <div class="kpi-meta">F1-Score: ${m.f1_score}%</div>
    </div>
    <div class="kpi-card" style="--kpi-accent:#a855f7">
      <div class="kpi-label">GridSearchCV</div>
      <div class="kpi-value">${m.hyperparameters.grid_search ? "Tuned" : "Baseline"}</div>
      <div class="kpi-meta">Scikit-learn RandomForestClassifier</div>
    </div>
  `;

  document.getElementById("confusion-matrix-box").innerHTML = `
    <div class="cm-grid">
      <div></div>
      <div class="cm-head">Pred: Retain</div>
      <div class="cm-head">Pred: Churn</div>
      <div class="cm-side">Actual:<br>Retain</div>
      <div class="cm-cell good"><strong>${cm.tn}</strong><span>True Negative</span></div>
      <div class="cm-cell warn"><strong>${cm.fp}</strong><span>False Positive</span></div>
      <div class="cm-side">Actual:<br>Churn</div>
      <div class="cm-cell warn"><strong>${cm.fn}</strong><span>False Negative</span></div>
      <div class="cm-cell good"><strong>${cm.tp}</strong><span>True Positive</span></div>
    </div>
  `;

  document.getElementById("cleaning-audit-box").innerHTML = `
    <div class="spec-grid" style="margin-bottom:14px;">
      <div class="spec-item"><span>Rows Ingested</span><strong>${clean.rows_ingested.toLocaleString()}</strong></div>
      <div class="spec-item"><span>Coerced TotalCharges NAs</span><strong>${clean.coerced_total_charges_missing} rows imputed</strong></div>
      <div class="spec-item"><span>Median Imputed Value</span><strong>$${clean.median_total_charges_imputed.toLocaleString()}</strong></div>
      <div class="spec-item"><span>Categorical Dimensions</span><strong>${Object.keys(data.encoding_catalog).length} LabelEncoders</strong></div>
    </div>
    <table class="data-table">
      <thead><tr><th>StandardScaler Feature</th><th>Mean</th><th>Std Dev</th><th>Median Imputer</th></tr></thead>
      <tbody>
        ${data.scaler_summary
          .map(
            (s) => `
          <tr>
            <td><strong>${escapeHtml(s.label)}</strong></td>
            <td>${s.mean}</td>
            <td>${s.std}</td>
            <td>${s.median}</td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;

  document.getElementById("encoding-catalog-grid").innerHTML = Object.entries(data.encoding_catalog)
    .map(
      ([col, classes]) => `
    <div class="enc-card">
      <strong>${escapeHtml(col)}</strong>
      <div class="enc-tags">
        ${classes.map((cls, i) => `<span class="enc-tag">${i}: ${escapeHtml(cls)}</span>`).join("")}
      </div>
    </div>
  `
    )
    .join("");
}

/* ---------------- BATCH SCORING & API VIEW ---------------- */
function renderBatchResults(res) {
  state.lastBatchResult = res;
  const s = res.summary;
  const summaryBox = document.getElementById("batch-summary-box");
  summaryBox.classList.remove("hidden");
  summaryBox.innerHTML = `
    <div class="spec-item"><span>Scored Accounts</span><strong>${s.total_scored}</strong></div>
    <div class="spec-item"><span>High Risk (&ge; ${state.thresholdPct}%)</span><strong style="color:#fda4af">${s.high_risk}</strong></div>
    <div class="spec-item"><span>Revenue at Risk</span><strong>$${s.monthly_revenue_at_risk.toLocaleString()}/mo</strong></div>
  `;

  const card = document.getElementById("batch-results-card");
  card.classList.remove("hidden");
  document.getElementById("batch-tbody").innerHTML = res.results
    .map(
      (r) => `
    <tr>
      <td><strong>${escapeHtml(r.customerID)}</strong></td>
      <td>${escapeHtml(r.Contract)}</td>
      <td>${escapeHtml(r.InternetService)}</td>
      <td>${r.tenure} mo</td>
      <td>$${r.MonthlyCharges.toFixed(2)}</td>
      <td><strong>${r.churn_percent}%</strong></td>
      <td><span class="risk-pill ${riskTierClass(r.risk_tier)}">${escapeHtml(r.risk_tier)}</span></td>
      <td>${escapeHtml(r.primary_action)} <span class="action-code">${escapeHtml(r.offer_code)}</span></td>
    </tr>
  `
    )
    .join("");
}

/* ---------------- EVENT WIRING ---------------- */
function wireEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => setActiveView(btn.dataset.view));
  });

  document.getElementById("quick-sim-btn").addEventListener("click", () => setActiveView("simulator"));
  document.getElementById("view-all-high-risk").addEventListener("click", () => {
    document.getElementById("filter-risk").value = "high";
    state.customerPage = 1;
    setActiveView("customers");
  });

  document.getElementById("export-report-btn").addEventListener("click", () => {
    window.location.href = `/api/export/retention-report?threshold=${state.thresholdPct}`;
  });

  // Global Threshold slider
  const threshSlider = document.getElementById("global-threshold-slider");
  threshSlider.addEventListener("input", () => {
    state.thresholdPct = parseInt(threshSlider.value, 10);
    document.getElementById("global-threshold-label").textContent = `${state.thresholdPct}%`;
  });
  threshSlider.addEventListener("change", () => {
    loadOverview();
    if (state.activeView === "customers") loadCustomers();
    if (state.activeView === "simulator") runSimulation();
    showToast(`Automated Action Threshold updated to ${state.thresholdPct}%`);
  });

  // Customer filters
  let searchTimer = null;
  document.getElementById("customer-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.customerPage = 1;
      loadCustomers();
    }, 220);
  });
  ["filter-risk", "filter-contract", "filter-sort"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      state.customerPage = 1;
      loadCustomers();
    });
  });
  document.getElementById("prev-page").addEventListener("click", () => {
    if (state.customerPage > 1) {
      state.customerPage--;
      loadCustomers();
    }
  });
  document.getElementById("next-page").addEventListener("click", () => {
    state.customerPage++;
    loadCustomers();
  });

  // Simulator controls
  document.getElementById("sim-monthly").addEventListener("input", (e) => {
    document.getElementById("sim-monthly-val").textContent = `$${parseFloat(e.target.value).toFixed(2)}`;
  });
  document.getElementById("sim-tenure").addEventListener("input", (e) => {
    document.getElementById("sim-tenure-val").textContent = `${e.target.value} mo`;
  });
  document.getElementById("sim-form").addEventListener("change", runSimulation);
  document.getElementById("sim-monthly").addEventListener("change", runSimulation);
  document.getElementById("sim-tenure").addEventListener("change", runSimulation);

  document.getElementById("sim-reset-btn").addEventListener("click", () => {
    if (state.simBaselineRecord) loadCustomerIntoSimulator(state.simBaselineRecord);
  });
  document.getElementById("sim-load-highrisk-btn").addEventListener("click", loadRandomHighRiskIntoSim);
  document.getElementById("sim-load-id-btn").addEventListener("click", async () => {
    const cid = document.getElementById("sim-customer-id-input").value.trim();
    if (!cid) return;
    try {
      const detail = await api.getCustomerDetail(cid, state.thresholdPct);
      loadCustomerIntoSimulator(detail.customer);
      showToast(`Loaded customer ${cid}`);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = btn.dataset.preset;
      if (p === "fibre-discount") {
        const cur = parseFloat(document.getElementById("sim-monthly").value);
        const next = Math.max(18, Math.round(cur * 0.9 * 2) / 2);
        document.getElementById("sim-monthly").value = next;
        document.getElementById("sim-monthly-val").textContent = `$${next.toFixed(2)}`;
      } else if (p === "one-year") {
        document.getElementById("sim-contract").value = "One year";
      } else if (p === "care-bundle") {
        if (document.getElementById("sim-internet").value === "No") {
          document.getElementById("sim-internet").value = "DSL";
        }
        document.getElementById("sim-techsupport").value = "Yes";
        document.getElementById("sim-security").value = "Yes";
      } else if (p === "autopay") {
        document.getElementById("sim-payment").value = "Bank transfer (automatic)";
      }
      runSimulation();
    });
  });

  // Retrain / GridSearchCV
  async function handleRetrain(useGridSearch) {
    const btn = useGridSearch ? document.getElementById("gridsearch-btn") : document.getElementById("retrain-btn");
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = useGridSearch ? "Running GridSearchCV..." : "Retraining...";
    try {
      await api.retrain(useGridSearch);
      await loadOverview();
      showToast(useGridSearch ? "GridSearchCV hyperparameter tuning complete" : "Random Forest model retrained");
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  }
  document.getElementById("retrain-btn").addEventListener("click", () => handleRetrain(false));
  document.getElementById("gridsearch-btn").addEventListener("click", () => handleRetrain(true));

  // Batch CSV Upload & Scoring
  const fileInput = document.getElementById("csv-file-input");
  const dropzone = document.getElementById("csv-dropzone");
  document.getElementById("choose-csv-btn").addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", async () => {
    if (!fileInput.files.length) return;
    try {
      const res = await api.scoreBatchFile(fileInput.files[0], state.thresholdPct);
      renderBatchResults(res);
      showToast(`Scored ${res.summary.total_scored} customers from CSV`);
    } catch (err) {
      showToast(err.message);
    }
  });
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", async (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    const file = e.dataTransfer.files[0];
    if (!file) return;
    try {
      const res = await api.scoreBatchFile(file, state.thresholdPct);
      renderBatchResults(res);
      showToast(`Scored ${res.summary.total_scored} customers`);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("score-sample-btn").addEventListener("click", async () => {
    try {
      const csvText = await api.getSampleCsv();
      const res = await api.scoreBatchText(csvText, state.thresholdPct);
      renderBatchResults(res);
      showToast(`Scored 25-customer Telco sample batch`);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("download-batch-csv-btn").addEventListener("click", () => {
    if (!state.lastBatchResult) return;
    const rows = state.lastBatchResult.results;
    const headers = ["customerID", "Contract", "InternetService", "tenure", "MonthlyCharges", "churn_percent", "risk_tier", "primary_action", "offer_code"];
    const csv = [
      headers.join(","),
      ...rows.map((r) => headers.map((h) => JSON.stringify(r[h] ?? "")).join(",")),
    ].join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "churnpulse_batch_scored.csv";
    a.click();
    URL.revokeObjectURL(url);
  });

  // Live API Tester
  document.querySelectorAll("[data-api-test]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = btn.dataset.apiTest;
      const preview = document.getElementById("api-response-preview");
      preview.textContent = "Loading...";
      try {
        let out;
        if (target === "overview") {
          out = await api.getOverview(state.thresholdPct);
        } else if (target === "predict") {
          out = await api.predict({
            Contract: "Month-to-month",
            InternetService: "Fiber optic",
            TechSupport: "No",
            OnlineSecurity: "No",
            PaymentMethod: "Electronic check",
            tenure: 4,
            MonthlyCharges: 92.5,
            threshold: state.thresholdPct,
          });
        } else {
          out = await api.simulate({
            baseline: {
              customerID: "DEMO-101",
              Contract: "Month-to-month",
              InternetService: "Fiber optic",
              TechSupport: "No",
              OnlineSecurity: "No",
              PaymentMethod: "Electronic check",
              tenure: 4,
              MonthlyCharges: 92.5,
            },
            overrides: { Contract: "One year", MonthlyCharges: 83.25, TechSupport: "Yes" },
            threshold: state.thresholdPct,
          });
        }
        preview.textContent = JSON.stringify(out, null, 2);
      } catch (err) {
        preview.textContent = `Error: ${err.message}`;
      }
    });
  });
}

async function init() {
  wireEvents();
  try {
    await loadOverview();
  } catch (err) {
    showToast(`Backend connection error: ${err.message}`);
  }
}

init();
