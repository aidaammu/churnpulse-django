/**
 * Custom SVG Visualizations & Data Rendering Helpers for ChurnPulse AI
 */

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function riskColor(percent, thresholdPct = 70) {
  if (percent >= thresholdPct) return "#f43f5e";
  if (percent >= 40) return "#f59e0b";
  return "#10b981";
}

export function riskTierClass(tier) {
  const t = String(tier || "").toLowerCase();
  if (t === "high") return "risk-high";
  if (t === "medium") return "risk-medium";
  return "risk-low";
}

export function renderRiskGauge(container, percent, thresholdPct = 70, subLabel = "Churn Risk") {
  const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
  const color = riskColor(clamped, thresholdPct);
  const r = 74;
  const cx = 100;
  const cy = 92;
  const circumference = Math.PI * r;
  const dashOffset = circumference * (1 - clamped / 100);

  // Threshold marker coordinates along semicircle (180 deg -> 0 deg)
  const theta = Math.PI * (1 - thresholdPct / 100);
  const mx1 = cx + (r - 10) * Math.cos(theta);
  const my1 = cy - (r - 10) * Math.sin(theta);
  const mx2 = cx + (r + 10) * Math.cos(theta);
  const my2 = cy - (r + 10) * Math.sin(theta);

  container.innerHTML = `
    <svg viewBox="0 0 200 116" width="210" height="122" role="img" aria-label="${clamped.toFixed(1)}% ${escapeHtml(subLabel)}">
      <path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}"
            fill="none" stroke="rgba(148,163,184,0.16)" stroke-width="14" stroke-linecap="round" />
      <path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}"
            fill="none" stroke="${color}" stroke-width="14" stroke-linecap="round"
            stroke-dasharray="${circumference.toFixed(2)}"
            stroke-dashoffset="${dashOffset.toFixed(2)}" />
      <line x1="${mx1.toFixed(1)}" y1="${my1.toFixed(1)}" x2="${mx2.toFixed(1)}" y2="${my2.toFixed(1)}"
            stroke="#fbbf24" stroke-width="2.5" stroke-linecap="round" />
      <text x="${cx}" y="${cy - 18}" text-anchor="middle" fill="#f8fafc" font-size="27" font-weight="750">${clamped.toFixed(1)}%</text>
      <text x="${cx}" y="${cy + 3}" text-anchor="middle" fill="#94a3b8" font-size="11">${escapeHtml(subLabel)}</text>
      <text x="24" y="${cy + 18}" fill="#64748b" font-size="10">0%</text>
      <text x="168" y="${cy + 18}" fill="#64748b" font-size="10">100%</text>
    </svg>
  `;
}

export function renderContractChart(container, contractData) {
  const width = 480;
  const height = 190;
  const maxVal = Math.max(55, ...contractData.map((d) => Math.max(d.churn_rate, d.predicted_risk)));
  const padLeft = 116;
  const barAreaW = width - padLeft - 62;
  const rowH = 52;

  const rowsSvg = contractData
    .map((d, idx) => {
      const y = 16 + idx * rowH;
      const wActual = (d.churn_rate / maxVal) * barAreaW;
      const wPred = (d.predicted_risk / maxVal) * barAreaW;
      const color = d.risk_label === "High" ? "#f43f5e" : d.risk_label === "Low" ? "#f59e0b" : "#10b981";
      return `
        <g>
          <text x="${padLeft - 10}" y="${y + 13}" text-anchor="end" fill="#e2e8f0" font-size="12.5" font-weight="600">${escapeHtml(d.contract)}</text>
          <text x="${padLeft - 10}" y="${y + 28}" text-anchor="end" fill="#64748b" font-size="10.5">${d.customers.toLocaleString()} accts</text>
          <rect x="${padLeft}" y="${y + 2}" width="${barAreaW}" height="12" rx="6" fill="rgba(148,163,184,0.1)" />
          <rect x="${padLeft}" y="${y + 2}" width="${Math.max(4, wActual).toFixed(1)}" height="12" rx="6" fill="${color}" />
          <rect x="${padLeft}" y="${y + 18}" width="${Math.max(4, wPred).toFixed(1)}" height="7" rx="3.5" fill="#38bdf8" opacity="0.85" />
          <text x="${padLeft + Math.max(4, wActual) + 8}" y="${y + 12}" fill="#f8fafc" font-size="11.5" font-weight="700">${d.churn_rate}%</text>
          <text x="${padLeft + Math.max(4, wPred) + 8}" y="${y + 25}" fill="#7dd3fc" font-size="10">${d.predicted_risk}% pred</text>
        </g>
      `;
    })
    .join("");

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="190" role="img" aria-label="Contract churn risk chart">
      ${rowsSvg}
      <g transform="translate(${padLeft}, ${height - 14})">
        <circle cx="5" cy="0" r="4" fill="#f43f5e" />
        <text x="14" y="3" fill="#94a3b8" font-size="10.5">Historical Churn Rate</text>
        <circle cx="145" cy="0" r="4" fill="#38bdf8" />
        <text x="154" y="3" fill="#94a3b8" font-size="10.5">Mean Predicted Risk</text>
      </g>
    </svg>
  `;
}

export function renderRiskHistogram(container, distData, thresholdPct = 70) {
  const width = 480;
  const height = 225;
  const padL = 38;
  const padB = 34;
  const padT = 20;
  const chartW = width - padL - 16;
  const chartH = height - padT - padB;
  const maxCount = Math.max(10, ...distData.map((d) => d.count));
  const colW = chartW / distData.length;

  const bars = distData
    .map((d, i) => {
      const barH = (d.count / maxCount) * chartH;
      const x = padL + i * colW + 4;
      const y = padT + (chartH - barH);
      const binStart = i * 10;
      const fill = binStart >= thresholdPct ? "#f43f5e" : binStart >= 40 ? "#f59e0b" : "#10b981";
      return `
        <g>
          <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${(colW - 8).toFixed(1)}" height="${Math.max(2, barH).toFixed(1)}"
                rx="4" fill="${fill}" opacity="0.88">
            <title>${escapeHtml(d.range)}: ${d.count.toLocaleString()} customers</title>
          </rect>
          <text x="${(x + (colW - 8) / 2).toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle" fill="#cbd5e1" font-size="9.5">${d.count}</text>
          <text x="${(x + (colW - 8) / 2).toFixed(1)}" y="${height - 12}" text-anchor="middle" fill="#64748b" font-size="9.5">${i * 10}%</text>
        </g>
      `;
    })
    .join("");

  const threshX = padL + (thresholdPct / 100) * chartW;

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="225" role="img" aria-label="Risk distribution histogram">
      <line x1="${padL}" y1="${padT + chartH}" x2="${width - 14}" y2="${padT + chartH}" stroke="rgba(148,163,184,0.25)" />
      ${bars}
      <line x1="${threshX.toFixed(1)}" y1="${padT - 6}" x2="${threshX.toFixed(1)}" y2="${padT + chartH}" stroke="#fbbf24" stroke-dasharray="4 3" stroke-width="1.8" />
      <text x="${Math.min(width - 75, threshX + 5).toFixed(1)}" y="${padT + 4}" fill="#fbbf24" font-size="10" font-weight="600">Action &ge; ${thresholdPct}%</text>
    </svg>
  `;
}

export function renderFeatureImpacts(container, impacts) {
  if (!impacts || impacts.length === 0) {
    container.innerHTML = `<p class="muted">Values match population neutral baseline; minimal feature deviation.</p>`;
    return;
  }
  const maxAbs = Math.max(5, ...impacts.map((i) => Math.abs(i.impact)));
  container.innerHTML = impacts
    .map((item) => {
      const pctWidth = Math.min(48, (Math.abs(item.impact) / maxAbs) * 48);
      const isPos = item.impact >= 0;
      const sign = isPos ? "+" : "";
      const textColor = isPos ? "#fda4af" : "#6ee7b7";
      return `
        <div class="impact-row">
          <div class="impact-label">
            <strong>${escapeHtml(item.label)}</strong>
            <span>${escapeHtml(item.value)}</span>
          </div>
          <div class="impact-bar-track" title="${sign}${item.impact}% risk shift">
            <div class="impact-center-line"></div>
            <div class="impact-fill ${isPos ? "pos" : "neg"}" style="width: ${pctWidth.toFixed(1)}%"></div>
          </div>
          <strong class="tabular" style="text-align:right; color:${textColor}">${sign}${item.impact.toFixed(1)}%</strong>
        </div>
      `;
    })
    .join("");
}

export function renderFeatureImportanceBars(container, items, limit = 8) {
  const top = (items || []).slice(0, limit);
  const maxImp = Math.max(1, ...top.map((i) => i.importance));
  container.innerHTML = `
    <div class="bar-list">
      ${top
        .map(
          (item) => `
          <div class="bar-row">
            <div class="bar-row-head">
              <span>${escapeHtml(item.label)}</span>
              <strong class="tabular">${item.importance.toFixed(1)}%</strong>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width: ${((item.importance / maxImp) * 100).toFixed(1)}%"></div>
            </div>
          </div>
        `
        )
        .join("")}
    </div>
  `;
}
