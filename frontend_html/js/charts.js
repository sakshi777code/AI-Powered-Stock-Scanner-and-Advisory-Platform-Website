/* StockAI Pro — Chart.js Manager */
window.StockCharts = (() => {
  const instances = {};

  const PALETTE = [
    "#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#ec4899",
    "#8b5cf6", "#14b8a6", "#3b82f6", "#f43f5e", "#84cc16",
    "#a855f7", "#22d3ee", "#fb923c", "#34d399", "#60a5fa",
  ];

  function themeColors() {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    return {
      text: isLight ? "#334155" : "#94a3b8",
      grid: isLight ? "rgba(15, 23, 42, 0.08)" : "rgba(148, 163, 184, 0.12)",
      tooltipBg: isLight ? "#ffffff" : "#0b1220",
      tooltipText: isLight ? "#0f172a" : "#f8fafc",
      tooltipBorder: isLight ? "rgba(15, 23, 42, 0.15)" : "rgba(148, 163, 184, 0.25)",
    };
  }

  function destroy(key) {
    if (instances[key]) {
      instances[key].destroy();
      delete instances[key];
    }
  }

  function baseTooltip(c) {
    return {
      backgroundColor: c.tooltipBg,
      titleColor: c.tooltipText,
      bodyColor: c.tooltipText,
      borderColor: c.tooltipBorder,
      borderWidth: 1,
      padding: 10,
      cornerRadius: 10,
    };
  }

  function renderVolumeDonut(canvasId, items) {
    destroy(canvasId);
    const el = document.getElementById(canvasId);
    if (!el || !items || !items.length) return;
    const c = themeColors();

    instances[canvasId] = new Chart(el, {
      type: "doughnut",
      data: {
        labels: items.map((i) => (i.symbol || i.name || "").replace(".NS", "")),
        datasets: [{
          data: items.map((i) => Number(i.volume || 0)),
          backgroundColor: items.map((_, idx) => PALETTE[idx % PALETTE.length]),
          borderWidth: 0,
          hoverOffset: 8,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: { position: "bottom", labels: { color: c.text, boxWidth: 10, font: { size: 11 } } },
          tooltip: baseTooltip(c),
        },
      },
    });
  }

  function renderPriceBar(canvasId, items) {
    destroy(canvasId);
    const el = document.getElementById(canvasId);
    if (!el || !items || !items.length) return;
    const c = themeColors();
    const ctx = el.getContext("2d");
    const grad = ctx.createLinearGradient(0, 0, 0, 260);
    grad.addColorStop(0, "rgba(99, 102, 241, 0.92)");
    grad.addColorStop(1, "rgba(6, 182, 212, 0.35)");

    instances[canvasId] = new Chart(el, {
      type: "bar",
      data: {
        labels: items.map((i) => (i.symbol || "").replace(".NS", "")),
        datasets: [{
          label: "Price (₹)",
          data: items.map((i) => Number(i.price || 0)),
          backgroundColor: grad,
          borderRadius: 8,
          maxBarThickness: 38,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: baseTooltip(c),
        },
        scales: {
          x: { ticks: { color: c.text, font: { size: 11 } }, grid: { display: false } },
          y: { ticks: { color: c.text, font: { size: 11 } }, grid: { color: c.grid } },
        },
      },
    });
  }

  function renderWatchlistLine(canvasId, items) {
    destroy(canvasId);
    const el = document.getElementById(canvasId);
    if (!el || !items || !items.length) return;
    const c = themeColors();

    instances[canvasId] = new Chart(el, {
      type: "bar",
      data: {
        labels: items.map((i) => (i.symbol || "").replace(".NS", "")),
        datasets: [{
          label: "Price (₹)",
          data: items.map((i) => Number(i.price || 0)),
          backgroundColor: items.map((i) =>
            Number(i.change_pct || 0) >= 0 ? "rgba(16, 185, 129, 0.78)" : "rgba(244, 63, 94, 0.78)"
          ),
          borderRadius: 8,
          maxBarThickness: 44,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: baseTooltip(c) },
        scales: {
          x: { ticks: { color: c.text }, grid: { display: false } },
          y: { ticks: { color: c.text }, grid: { color: c.grid } },
        },
      },
    });
  }

  function renderAllocationDonut(canvasId, holdings) {
    destroy(canvasId);
    const el = document.getElementById(canvasId);
    if (!el || !holdings || !holdings.length) return;
    const c = themeColors();

    instances[canvasId] = new Chart(el, {
      type: "doughnut",
      data: {
        labels: holdings.map((h) => h.symbol),
        datasets: [{
          data: holdings.map((h) => Number(h.current_value || h.qty * h.current_price || 0)),
          backgroundColor: holdings.map((_, i) => PALETTE[i % PALETTE.length]),
          borderWidth: 0,
          hoverOffset: 8,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "65%",
        plugins: {
          legend: { position: "bottom", labels: { color: c.text, boxWidth: 10, font: { size: 11 } } },
          tooltip: baseTooltip(c),
        },
      },
    });
  }

  function renderHistoryArea(canvasId, candles) {
    destroy(canvasId);
    const el = document.getElementById(canvasId);
    if (!el || !candles || !candles.length) return;
    const c = themeColors();
    const first = candles[0]?.close ?? 0;
    const last = candles[candles.length - 1]?.close ?? 0;
    const up = last >= first;
    const lineColor = up ? "#10b981" : "#f43f5e";
    const fillBg = up ? "rgba(16, 185, 129, 0.16)" : "rgba(244, 63, 94, 0.16)";

    instances[canvasId] = new Chart(el, {
      type: "line",
      data: {
        labels: candles.map((pt) => pt.time),
        datasets: [{
          label: "Close (₹)",
          data: candles.map((pt) => pt.close),
          borderColor: lineColor,
          backgroundColor: fillBg,
          fill: true,
          tension: 0.35,
          borderWidth: 2.5,
          pointRadius: 3,
          pointHoverRadius: 6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: baseTooltip(c) },
        scales: {
          x: { ticks: { color: c.text, maxTicksLimit: 7 }, grid: { display: false } },
          y: { ticks: { color: c.text }, grid: { color: c.grid } },
        },
      },
    });
  }

  let candleChartInstance = null;

  function renderCandlestickChart(containerId, ohlcBarId, candles) {
    const el = document.getElementById(containerId);
    const bar = document.getElementById(ohlcBarId);
    if (!el || !candles || !candles.length) return;

    if (candleChartInstance) {
      candleChartInstance.remove();
      candleChartInstance = null;
    }
    el.innerHTML = "";

    if (!window.LightweightCharts) {
      el.innerHTML = `<div style="padding:40px;text-align:center;color:#94a3b8">Chart library unavailable offline.</div>`;
      return;
    }

    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const chart = window.LightweightCharts.createChart(el, {
      width: el.clientWidth || 500,
      height: el.clientHeight || 290,
      layout: {
        background: { type: "solid", color: "transparent" },
        textColor: isLight ? "#334155" : "#94a3b8",
        fontFamily: "JetBrains Mono, monospace",
      },
      grid: {
        vertLines: { color: isLight ? "rgba(15,23,42,0.06)" : "rgba(148,163,184,0.08)" },
        horzLines: { color: isLight ? "rgba(15,23,42,0.06)" : "rgba(148,163,184,0.08)" },
      },
      crosshair: { mode: window.LightweightCharts.CrosshairMode.Normal },
      rightPriceScale: { borderColor: isLight ? "rgba(15,23,42,0.12)" : "rgba(148,163,184,0.18)" },
      timeScale: { borderColor: isLight ? "rgba(15,23,42,0.12)" : "rgba(148,163,184,0.18)" },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#f43f5e",
      borderUpColor: "#10b981",
      borderDownColor: "#f43f5e",
      wickUpColor: "#10b981",
      wickDownColor: "#f43f5e",
    });

    const formatted = candles.map((d) => ({
      time: d.time,
      open: Number(d.open),
      high: Number(d.high),
      low: Number(d.low),
      close: Number(d.close),
    }));
    candleSeries.setData(formatted);

    // Subtle synthetic volume histogram synced to candle direction
    const volSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
      scaleMargins: { top: 0.78, bottom: 0 },
    });
    volSeries.setData(
      formatted.map((d) => ({
        time: d.time,
        value: Math.max(10, Math.round(Math.abs(d.close - d.open) * 120 + (d.high - d.low) * 80)),
        color: d.close >= d.open ? "rgba(16,185,129,0.28)" : "rgba(244,63,94,0.28)",
      }))
    );

    const updateBar = (pt) => {
      if (!bar || !pt) return;
      const cls = pt.close >= pt.open ? "pos" : "neg";
      bar.innerHTML = `
        <span>O: <strong>₹${pt.open.toFixed(2)}</strong></span>
        <span>H: <strong>₹${pt.high.toFixed(2)}</strong></span>
        <span>L: <strong>₹${pt.low.toFixed(2)}</strong></span>
        <span>C: <strong class="${cls}">₹${pt.close.toFixed(2)}</strong></span>
      `;
    };
    updateBar(formatted[formatted.length - 1]);

    chart.subscribeCrosshairMove((param) => {
      if (param && param.seriesData) {
        const d = param.seriesData.get(candleSeries);
        if (d) updateBar(d);
      }
    });

    chart.timeScale().fitContent();
    candleChartInstance = chart;

    const ro = new ResizeObserver(() => {
      if (candleChartInstance && el.clientWidth > 0) {
        candleChartInstance.applyOptions({ width: el.clientWidth });
      }
    });
    ro.observe(el);
  }

  return {
    renderVolumeDonut,
    renderPriceBar,
    renderWatchlistLine,
    renderAllocationDonut,
    renderHistoryArea,
    renderCandlestickChart,
  };
})();
