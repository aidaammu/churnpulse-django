/**
 * ChurnPulse AI REST API Client
 */

const API_BASE = window.CHURNPULSE_API_BASE || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    if (contentType.includes("application/json")) {
      const err = await response.json();
      message = err.error || message;
    }
    throw new Error(message);
  }
  if (contentType.includes("application/json")) {
    return response.json();
  }
  return response.text();
}

export const api = {
  health: () => request("/api/health"),
  getOverview: (threshold) => request(`/api/overview?threshold=${encodeURIComponent(threshold)}`),
  listCustomers: (params) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/customers?${qs}`);
  },
  getCustomerDetail: (customerId, threshold) =>
    request(`/api/customers/${encodeURIComponent(customerId)}?threshold=${encodeURIComponent(threshold)}`),
  predict: (payload) =>
    request("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  simulate: (payload) =>
    request("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  scoreBatchFile: (file, threshold) => {
    const form = new FormData();
    form.append("file", file);
    form.append("threshold", String(threshold));
    return request("/api/batch-score", { method: "POST", body: form });
  },
  scoreBatchText: (csvText, threshold) =>
    request("/api/batch-score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ csv_text: csvText, threshold }),
    }),
  getSampleCsv: () => request("/api/batch-sample"),
  retrain: (useGridSearch) =>
    request("/api/retrain", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ use_grid_search: useGridSearch }),
    }),
};
