/* StockAI Pro — Pure HTML5/CSS3/JS Single Page Application */
(() => {
  const api = window.StockAPI;
  const charts = window.StockCharts;

  const state = {
    view: "dashboard",
    summary: null,
    stocks: [],
    watchlist: [],
    watchlistSet: new Set(),
    portfolio: [],
    selectedHolding: null,
    signalFilter: "ALL",
    tradeCtx: null,
    alerts: [],
  };

  const $ = (id) => document.getElementById(id);
  const fmtMoney = (n) =>
    "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const fmtInt = (n) => Number(n || 0).toLocaleString("en-IN");

  /* ===== TOASTS ===== */
  function toast(message, type = "info") {
    const container = $("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(-6px)";
      setTimeout(() => el.remove(), 220);
    }, 3200);
  }

  /* ===== THEME & CREATIVE UI ===== */
  function initTheme() {
    const saved = localStorage.getItem("stockai_theme") || "dark";
    document.documentElement.setAttribute("data-theme", saved);
    const savedAccent = localStorage.getItem("stockai_accent") || "indigo";
    document.documentElement.setAttribute("data-accent", savedAccent);
    document.querySelectorAll(".accent-dot").forEach((d) =>
      d.classList.toggle("active", d.dataset.accent === savedAccent)
    );

    $("theme-toggle")?.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme");
      const next = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("stockai_theme", next);
      renderCurrentViewCharts();
    });

    document.querySelectorAll(".accent-dot").forEach((dot) =>
      dot.addEventListener("click", () => {
        const acc = dot.dataset.accent;
        document.documentElement.setAttribute("data-accent", acc);
        localStorage.setItem("stockai_accent", acc);
        document.querySelectorAll(".accent-dot").forEach((d) =>
          d.classList.toggle("active", d === dot)
        );
        renderCurrentViewCharts();
      })
    );

    // Subtle cursor spotlight glow on glass cards
    document.addEventListener("mousemove", (e) => {
      const card = e.target.closest(".kpi-card, .card");
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${e.clientX - rect.left}px`);
      card.style.setProperty("--my", `${e.clientY - rect.top}px`);
    });
  }

  /* ===== AUTH ===== */
  function switchAuthTab(tab) {
    document.querySelectorAll(".auth-tab").forEach((b) =>
      b.classList.toggle("active", b.dataset.authTab === tab)
    );
    $("login-form").classList.toggle("active", tab === "login");
    $("signup-form").classList.toggle("active", tab === "signup");
    $("verify-form").classList.toggle("active", tab === "verify");
  }

  function showAuth() {
    $("auth-view").classList.remove("hidden");
    $("app-shell").classList.add("hidden");
  }

  async function enterApp() {
    $("auth-view").classList.add("hidden");
    $("app-shell").classList.remove("hidden");

    const cached = api.getCachedUser();
    if (cached?.username) setUserUI(cached.username);

    api.me()
      .then((u) => {
        if (u?.username) {
          localStorage.setItem("stockai_user", JSON.stringify(u));
          setUserUI(u.username);
        }
      })
      .catch(() => {});

    await Promise.all([loadDashboard(), loadScanner(), loadWatchlist(), loadPortfolio(), loadAlerts()]);
    setView("dashboard");
  }

  function setUserUI(name) {
    $("user-name").textContent = name;
    $("user-avatar").textContent = name.charAt(0).toUpperCase();
  }

  function bindAuth() {
    document.querySelectorAll(".auth-tab").forEach((btn) =>
      btn.addEventListener("click", () => switchAuthTab(btn.dataset.authTab))
    );
    document.querySelectorAll("[data-switch-auth]").forEach((a) =>
      a.addEventListener("click", (e) => {
        e.preventDefault();
        switchAuthTab(a.dataset.switchAuth);
      })
    );

    $("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = $("login-email").value.trim();
      const password = $("login-password").value;
      if (!email || !password) return toast("Email and password required", "error");
      const btn = $("login-btn");
      btn.disabled = true;
      try {
        const res = await api.login({ email, password });
        api.setSession(res.access_token, res.user);
        toast(`Welcome back, ${res.user?.username || "Trader"}!`, "success");
        await enterApp();
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    $("signup-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const username = $("signup-username").value.trim();
      const email = $("signup-email").value.trim();
      const password = $("signup-password").value;
      if (!username || !email || password.length < 4) {
        return toast("Name, email & password (4+ chars) required", "error");
      }
      const btn = $("signup-btn");
      btn.disabled = true;
      try {
        await api.register({ username, email, password });
        $("verify-email").value = email;
        switchAuthTab("verify");
        toast("Account created! Check backend terminal for your 6-digit OTP.", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    $("verify-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = $("verify-email").value.trim();
      const otp = $("verify-otp").value.trim();
      if (!email || !otp) return toast("Email and OTP required", "error");
      const btn = $("verify-btn");
      btn.disabled = true;
      try {
        await api.verifyOtp({ email, otp });
        $("login-email").value = email;
        switchAuthTab("login");
        toast("Email verified! You can now sign in.", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    $("logout-btn").addEventListener("click", () => {
      api.clearSession();
      toast("Signed out", "info");
      showAuth();
    });
  }

  /* ===== NAVIGATION ===== */
  function setView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".view").forEach((v) =>
      v.classList.toggle("active", v.id === `view-${viewName}`)
    );
    document.querySelectorAll(".nav-item").forEach((n) =>
      n.classList.toggle("active", n.dataset.view === viewName)
    );
    if (window.innerWidth <= 860) $("sidebar").classList.remove("mobile-open");
    renderCurrentViewCharts();
  }

  function renderCurrentViewCharts() {
    if (state.view === "dashboard" && state.summary) {
      const limit = Number($("dash-limit").value || 10);
      charts.renderVolumeDonut("dash-volume-chart", (state.summary.volume_distribution || []).slice(0, limit));
      charts.renderPriceBar("dash-price-chart", (state.summary.top_10_prices || []).slice(0, limit));
    } else if (state.view === "watchlist" && state.watchlist.length) {
      charts.renderWatchlistLine("watchlist-chart", state.watchlist);
    } else if (state.view === "portfolio" && state.portfolio.length) {
      charts.renderAllocationDonut("pf-alloc-chart", state.portfolio);
      loadHoldingChart(state.selectedHolding || state.portfolio[0].symbol);
    }
  }

  /* ===== TICKER TAPE ===== */
  function renderTicker() {
    const track = $("ticker-track");
    if (!state.stocks.length) return;
    const html = state.stocks.slice(0, 16).map((s) => {
      const chg = Number(s.change_pct ?? 0);
      const cls = chg >= 0 ? "pos" : "neg";
      const sign = chg >= 0 ? "+" : "";
      return `<span class="ticker-item" data-sym="${s.symbol}">
        <span class="sym">${s.symbol.replace(".NS", "")}</span>
        <span class="mono">${fmtMoney(s.close)}</span>
        <span class="${cls}">${sign}${chg.toFixed(2)}%</span>
      </span>`;
    }).join("");
    track.innerHTML = html + html; // seamless loop
    track.querySelectorAll("[data-sym]").forEach((el) =>
      el.addEventListener("click", () => {
        $("scanner-search").value = el.dataset.sym;
        setView("scanner");
        renderScanner();
      })
    );
  }

  /* ===== DASHBOARD ===== */
  async function loadDashboard() {
    try {
      const d = await api.dashboardSummary();
      state.summary = d;
      $("kpi-total").textContent = fmtInt(d.total_stocks);
      $("kpi-source").textContent = d.source === "user" ? "Source: Custom upload" : "Source: Default NSE";
      $("dash-subtitle").textContent = d.source === "user"
        ? "Live insights from your uploaded dataset"
        : "Real-time insights from default NSE market data";
      $("kpi-avg").textContent = fmtMoney(d.average_price);
      $("kpi-median").textContent = `Median: ${fmtMoney(d.median_price)}`;
      $("kpi-high").textContent = fmtMoney(d.highest_price);
      $("kpi-low").textContent = `Low: ${fmtMoney(d.lowest_price)}`;
      $("kpi-sentiment").textContent = d.market_status || "Neutral";
      $("kpi-volume").textContent = `Total Vol: ${fmtInt(d.total_volume)}`;

      const g = Number(d.gainers_count || 0);
      const l = Number(d.losers_count || 0);
      const totalGL = g + l || 1;
      $("breadth-fill").style.width = `${Math.round((g / totalGL) * 100)}%`;
      const bBadge = $("kpi-breadth-badge");
      bBadge.textContent = `${g}▲ / ${l}▼`;
      bBadge.className = `signal-pill ${String(d.market_status || "neutral").toLowerCase()}`;

      const moodPill = $("live-mood-pill");
      const moodText = $("live-mood-text");
      if (moodPill && moodText) {
        const status = String(d.market_status || "LIVE").toUpperCase();
        moodText.textContent = `${status} · LIVE`;
        moodPill.classList.toggle("bearish", status === "BEARISH");
      }

      renderMovers("top-gainers-list", d.top_gainers || [], true);
      renderMovers("top-losers-list", d.top_losers || [], false);
      renderCurrentViewCharts();
    } catch (err) {
      toast(`Dashboard error: ${err.message}`, "error");
    }
  }

  function renderMovers(containerId, list, isGain) {
    const el = $(containerId);
    if (!list.length) {
      el.innerHTML = `<p class="muted">Upload a file with Open & Close columns to see movers.</p>`;
      return;
    }
    el.innerHTML = list.map((s) => `
      <div class="mover-item">
        <strong>${s.symbol}</strong>
        <span class="mono">${fmtMoney(s.price)}</span>
        <span class="${isGain ? "pos" : "neg"} mono">${isGain ? "+" : ""}${Number(s.change_pct).toFixed(2)}%</span>
        <button class="btn-buy" data-quick-buy="${s.symbol}" data-quick-price="${s.price}">+ Buy</button>
      </div>
    `).join("");
    el.querySelectorAll("[data-quick-buy]").forEach((btn) =>
      btn.addEventListener("click", () =>
        openTradeModal("buy", btn.dataset.quickBuy, Number(btn.dataset.quickPrice))
      )
    );
  }

  /* ===== SCANNER ===== */
  async function loadScanner() {
    try {
      const rows = await api.scannerTable();
      state.stocks = Array.isArray(rows) ? rows : [];
      renderTicker();
      renderScanner();
    } catch (err) {
      toast(`Scanner error: ${err.message}`, "error");
    }
  }

  function renderScanner() {
    const q = ($("scanner-search").value || "").trim().toLowerCase();
    const sort = $("scanner-sort").value;
    const filtered = state.stocks
      .filter((r) => {
        const okQ = !q || r.symbol.toLowerCase().includes(q);
        const okS = state.signalFilter === "ALL" || r.signal === state.signalFilter;
        return okQ && okS;
      })
      .sort((a, b) => {
        const ap = state.watchlistSet.has(a.symbol) ? 1 : 0;
        const bp = state.watchlistSet.has(b.symbol) ? 1 : 0;
        if (ap !== bp) return bp - ap;
        if (sort === "change_desc") return (b.change_pct ?? -999) - (a.change_pct ?? -999);
        if (sort === "price_desc") return (b.close ?? 0) - (a.close ?? 0);
        if (sort === "price_asc") return (a.close ?? 0) - (b.close ?? 0);
        if (sort === "volume_desc") return (b.volume ?? 0) - (a.volume ?? 0);
        if (sort === "score_desc") return (b.score ?? 0) - (a.score ?? 0);
        return 0;
      });

    const tbody = $("scanner-tbody");
    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="9" style="text-align:center;padding:28px;color:var(--muted)">No matching stocks found.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered.map((r) => {
      const starred = state.watchlistSet.has(r.symbol);
      const chg = r.change_pct;
      const chgCls = chg == null ? "" : chg >= 0 ? "pos" : "neg";
      const chgTxt = chg == null ? "—" : `${chg >= 0 ? "+" : ""}${chg.toFixed(2)}%`;
      return `<tr class="${starred ? "pinned-row" : ""}">
        <td><strong>${r.symbol}</strong></td>
        <td class="mono">${r.open != null ? fmtMoney(r.open) : "—"}</td>
        <td class="mono"><strong>${r.close != null ? fmtMoney(r.close) : "—"}</strong></td>
        <td class="mono ${chgCls}">${chgTxt}</td>
        <td class="mono">${r.volume != null ? fmtInt(r.volume) : "—"}</td>
        <td><span class="signal-pill ${(r.signal || "neutral").toLowerCase()}">${r.signal}</span></td>
        <td><span class="score-bar"><span class="score-fill" style="width:${r.score ?? 50}%"></span></span><span class="mono">${r.score ?? 50}</span></td>
        <td><button class="star-btn ${starred ? "active" : ""}" data-star="${r.symbol}">${starred ? "★" : "☆"}</button></td>
        <td><button class="btn-buy" data-buy="${r.symbol}" data-price="${r.close ?? r.open ?? 0}">+ Buy</button></td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-star]").forEach((btn) =>
      btn.addEventListener("click", () => toggleWatch(btn.dataset.star))
    );
    tbody.querySelectorAll("[data-buy]").forEach((btn) =>
      btn.addEventListener("click", () =>
        openTradeModal("buy", btn.dataset.buy, Number(btn.dataset.price))
      )
    );
  }

  /* ===== WATCHLIST ===== */
  async function loadWatchlist() {
    try {
      const list = await api.watchlistEnriched();
      state.watchlist = Array.isArray(list) ? list : [];
      state.watchlistSet = new Set(state.watchlist.map((w) => w.symbol));
      $("sidebar-wl-count").textContent = state.watchlist.length;
      renderWatchlist();
      renderScanner();
    } catch {}
  }

  async function toggleWatch(symbol) {
    try {
      const res = await api.toggleWatchlist(symbol);
      toast(res.status === "added" ? `${symbol} pinned to Watchlist` : `${symbol} removed from Watchlist`, "success");
      await loadWatchlist();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderWatchlist() {
    const empty = $("watchlist-empty");
    const content = $("watchlist-content");
    if (!state.watchlist.length) {
      empty.classList.remove("hidden");
      content.classList.add("hidden");
      return;
    }
    empty.classList.add("hidden");
    content.classList.remove("hidden");

    const tbody = $("watchlist-tbody");
    tbody.innerHTML = state.watchlist.map((w) => {
      const chg = Number(w.change_pct || 0);
      return `<tr>
        <td><strong>${w.symbol}</strong></td>
        <td class="mono">${fmtMoney(w.price)}</td>
        <td class="mono ${chg >= 0 ? "pos" : "neg"}">${chg >= 0 ? "+" : ""}${chg.toFixed(2)}%</td>
        <td class="mono">${fmtInt(w.volume)}</td>
        <td><span class="signal-pill ${(w.trend || "neutral").toLowerCase()}">${w.trend || "NEUTRAL"}</span></td>
        <td class="mono">${w.score ?? 50}/100</td>
        <td style="display:flex;gap:8px">
          <button class="btn-buy" data-wl-buy="${w.symbol}" data-wl-price="${w.price}">+ Buy</button>
          <button class="btn btn-danger-soft btn-sm" data-wl-rm="${w.symbol}">Remove</button>
        </td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-wl-buy]").forEach((b) =>
      b.addEventListener("click", () => openTradeModal("buy", b.dataset.wlBuy, Number(b.dataset.wlPrice)))
    );
    tbody.querySelectorAll("[data-wl-rm]").forEach((b) =>
      b.addEventListener("click", async () => {
        try {
          await api.removeWatchlist(b.dataset.wlRm);
          toast(`${b.dataset.wlRm} removed`, "success");
          await loadWatchlist();
        } catch (err) { toast(err.message, "error"); }
      })
    );
    if (state.view === "watchlist") charts.renderWatchlistLine("watchlist-chart", state.watchlist);
  }

  /* ===== PORTFOLIO ===== */
  async function loadPortfolio() {
    try {
      const list = await api.portfolio();
      state.portfolio = Array.isArray(list) ? list : [];
      $("sidebar-pf-count").textContent = state.portfolio.length;
      if (!state.selectedHolding || !state.portfolio.some((h) => h.symbol === state.selectedHolding)) {
        state.selectedHolding = state.portfolio[0]?.symbol || null;
      }
      renderPortfolio();
    } catch {}
  }

  async function loadHoldingChart(symbol) {
    if (!symbol) return;
    $("pf-candle-title").textContent = `${symbol} — OHLC Candlestick`;
    try {
      const candles = await api.candles(symbol);
      charts.renderCandlestickChart("pf-candle-container", "pf-ohlc-bar", candles);
    } catch {}
  }

  function renderPortfolio() {
    let invested = 0, current = 0;
    state.portfolio.forEach((h) => {
      invested += Number(h.invested ?? h.qty * h.buy_price);
      current += Number(h.current_value ?? h.qty * h.current_price);
    });
    const pnl = current - invested;
    const pct = invested ? (pnl / invested) * 100 : 0;

    $("pf-invested").textContent = fmtMoney(invested);
    $("pf-current").textContent = fmtMoney(current);
    $("pf-count-meta").textContent = `${state.portfolio.length} holding(s)`;
    const pnlEl = $("pf-pnl");
    pnlEl.textContent = `${pnl >= 0 ? "+" : "-"}${fmtMoney(Math.abs(pnl))}`;
    pnlEl.style.color = pnl >= 0 ? "var(--emerald)" : "var(--rose)";
    $("pf-pnl-pct").textContent = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}% overall return`;

    const empty = $("portfolio-empty");
    const content = $("portfolio-content");
    if (!state.portfolio.length) {
      empty.classList.remove("hidden");
      content.classList.add("hidden");
      return;
    }
    empty.classList.add("hidden");
    content.classList.remove("hidden");

    const tbody = $("portfolio-tbody");
    tbody.innerHTML = state.portfolio.map((h) => {
      const hp = Number(h.pnl || 0);
      const hpct = Number(h.pnl_pct || 0);
      return `<tr data-hold="${h.symbol}" class="${h.symbol === state.selectedHolding ? "selected-row" : ""}" style="cursor:pointer">
        <td><strong>${h.symbol}</strong></td>
        <td class="mono">${h.qty}</td>
        <td class="mono">${fmtMoney(h.buy_price)}</td>
        <td class="mono">${fmtMoney(h.current_price)}</td>
        <td class="mono">${fmtMoney(h.current_value)}</td>
        <td class="mono ${hp >= 0 ? "pos" : "neg"}">${hp >= 0 ? "+" : ""}${fmtMoney(hp)}</td>
        <td class="mono ${hp >= 0 ? "pos" : "neg"}">${hp >= 0 ? "+" : ""}${hpct.toFixed(2)}%</td>
        <td><button class="btn btn-danger-soft btn-sm" data-sell="${h.symbol}" data-max="${h.qty}" data-price="${h.current_price}">Sell</button></td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-hold]").forEach((tr) =>
      tr.addEventListener("click", (e) => {
        if (e.target.closest("[data-sell]")) return;
        state.selectedHolding = tr.dataset.hold;
        renderPortfolio();
        loadHoldingChart(state.selectedHolding);
      })
    );
    tbody.querySelectorAll("[data-sell]").forEach((btn) =>
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        openTradeModal("sell", btn.dataset.sell, Number(btn.dataset.price), Number(btn.dataset.max));
      })
    );

    if (state.view === "portfolio") {
      charts.renderAllocationDonut("pf-alloc-chart", state.portfolio);
      loadHoldingChart(state.selectedHolding);
    }
  }

  /* ===== TRADE MODAL ===== */
  function openTradeModal(side, symbol, price, maxQty = null) {
    state.tradeCtx = { side, symbol, price, maxQty };
    $("trade-title").textContent = `${side === "buy" ? "Buy" : "Sell"} ${symbol}`;
    $("trade-meta").textContent =
      side === "buy"
        ? `Market price: ${fmtMoney(price)} · Merges with existing holding using weighted average cost.`
        : `Available: ${maxQty} share(s) · Current price: ${fmtMoney(price)}`;
    const qtyInput = $("trade-qty");
    qtyInput.value = 1;
    qtyInput.max = maxQty || 100000;
    $("trade-max-btn").classList.toggle("hidden", side !== "sell");
    $("trade-confirm").textContent = side === "buy" ? "Confirm Buy" : "Confirm Sell";
    updateTradeEst();
    $("trade-modal").classList.remove("hidden");
  }

  function updateTradeEst() {
    if (!state.tradeCtx) return;
    const qty = Math.max(0, Number($("trade-qty").value || 0));
    $("trade-est").textContent = fmtMoney(qty * state.tradeCtx.price);
  }

  function bindTradeModal() {
    $("trade-qty").addEventListener("input", updateTradeEst);
    $("trade-max-btn").addEventListener("click", () => {
      if (state.tradeCtx?.maxQty) {
        $("trade-qty").value = state.tradeCtx.maxQty;
        updateTradeEst();
      }
    });
    $("trade-cancel").addEventListener("click", () => $("trade-modal").classList.add("hidden"));
    $("trade-modal").addEventListener("click", (e) => {
      if (e.target.id === "trade-modal") $("trade-modal").classList.add("hidden");
    });
    $("trade-confirm").addEventListener("click", async () => {
      const ctx = state.tradeCtx;
      if (!ctx) return;
      const qty = Number($("trade-qty").value);
      if (!qty || qty <= 0) return toast("Enter a valid quantity", "error");
      if (ctx.side === "sell" && qty > ctx.maxQty) return toast(`Max available: ${ctx.maxQty}`, "error");

      $("trade-confirm").disabled = true;
      try {
        if (ctx.side === "buy") {
          await api.buy(ctx.symbol, qty, ctx.price);
          toast(`Bought ${qty} share(s) of ${ctx.symbol}`, "success");
        } else {
          const res = await api.sell(ctx.symbol, qty);
          toast(`Sold ${qty} ${ctx.symbol} · Realized P&L: ${res.realized_pnl >= 0 ? "+" : ""}${fmtMoney(res.realized_pnl)}`, "success");
        }
        $("trade-modal").classList.add("hidden");
        await loadPortfolio();
      } catch (err) {
        toast(err.message, "error");
      } finally {
        $("trade-confirm").disabled = false;
      }
    });
  }

  /* ===== FILE UPLOAD (Drag & Drop) ===== */
  function bindUpload() {
    const dz = $("dropzone");
    const input = $("file-input");
    $("file-btn").addEventListener("click", () => input.click());
    input.addEventListener("change", () => {
      if (input.files?.[0]) handleUpload(input.files[0]);
      input.value = "";
    });
    ["dragenter", "dragover"].forEach((ev) =>
      dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("dragover"); })
    );
    ["dragleave", "drop"].forEach((ev) =>
      dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("dragover"); })
    );
    dz.addEventListener("drop", (e) => {
      if (e.dataTransfer.files?.[0]) handleUpload(e.dataTransfer.files[0]);
    });
  }

  async function handleUpload(file) {
    try {
      toast(`Uploading ${file.name}…`, "info");
      const res = await api.uploadFile(file);
      toast(res.message || "File processed!", "success");
      await Promise.all([loadDashboard(), loadScanner(), loadWatchlist(), loadAlerts()]);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  /* ===== ENHANCED NOTIFICATION CENTER ===== */
  let notifFilter = "all";

  function renderAlertsList() {
    const filtered = notifFilter === "unread"
      ? state.alerts.filter((a) => !a.is_read)
      : state.alerts;

    const container = $("notif-list");
    if (!filtered.length) {
      container.innerHTML = `<div class="notif-empty">${notifFilter === "unread" ? "All caught up!" : "No active alerts"}</div>`;
      return;
    }

    container.innerHTML = filtered.map((a) => `
      <div class="notif-item ${a.is_read ? "" : "unread"}">
        <div class="notif-item-body">
          <div>${a.message}</div>
          <div class="notif-item-meta">
            <span>${a.symbol ? `<strong>${a.symbol}</strong>` : (a.alert_type || "system").toUpperCase()}</span>
            <span>${a.created_at ? new Date(a.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Just now"}</span>
          </div>
        </div>
        <div class="notif-item-actions">
          ${a.is_read ? "" : `<button class="notif-mini-btn" data-read-id="${a.id}" title="Mark read">✓</button>`}
          <button class="notif-mini-btn" data-del-id="${a.id}" title="Delete">×</button>
        </div>
      </div>
    `).join("");

    container.querySelectorAll("[data-read-id]").forEach((b) =>
      b.addEventListener("click", async () => {
        await api.readAlert(Number(b.dataset.readId)).catch(() => {});
        loadAlerts();
      })
    );
    container.querySelectorAll("[data-del-id]").forEach((b) =>
      b.addEventListener("click", async () => {
        await api.deleteAlert(Number(b.dataset.delId)).catch(() => {});
        loadAlerts();
      })
    );
  }

  async function loadAlerts() {
    try {
      const list = await api.alerts();
      state.alerts = (Array.isArray(list) ? list : []).filter(
        (a) => !String(a.message || "").toLowerCase().includes("test alert")
      );
      const unread = state.alerts.filter((a) => !a.is_read).length;
      const badge = $("notif-badge");
      badge.textContent = unread;
      badge.classList.toggle("hidden", unread === 0);
      renderAlertsList();
    } catch {}
  }

  function bindAlerts() {
    $("notif-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      $("notif-dropdown").classList.toggle("hidden");
    });
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".notif-wrap")) $("notif-dropdown").classList.add("hidden");
    });
    document.querySelectorAll(".notif-tab").forEach((t) =>
      t.addEventListener("click", () => {
        notifFilter = t.dataset.notifFilter;
        document.querySelectorAll(".notif-tab").forEach((x) => x.classList.toggle("active", x === t));
        renderAlertsList();
      })
    );
    $("notif-create-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const sym = $("notif-sym-input").value.trim().toUpperCase();
      const msg = $("notif-msg-input").value.trim();
      if (!msg) return;
      try {
        await api.createAlert(sym || null, sym ? `[${sym}] ${msg}` : msg);
        $("notif-sym-input").value = "";
        $("notif-msg-input").value = "";
        toast("Custom alert created!", "success");
        await loadAlerts();
      } catch (err) {
        toast(err.message, "error");
      }
    });
    $("notif-scan").addEventListener("click", async () => {
      try {
        const res = await api.scanAlerts();
        toast(res.new_alerts > 0 ? `${res.new_alerts} new alert(s) found!` : "Market scan complete — no new triggers", "success");
        await loadAlerts();
      } catch (err) { toast(err.message, "error"); }
    });
    $("notif-read-all").addEventListener("click", async () => {
      await api.readAllAlerts().catch(() => {});
      loadAlerts();
    });
    $("notif-clear").addEventListener("click", async () => {
      await api.clearAlerts().catch(() => {});
      loadAlerts();
    });
  }

  /* ===== LLM-STYLE MARKDOWN CHATBOT ===== */
  function renderSimpleMarkdown(md) {
    const escaped = String(md || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    const lines = escaped.split("\n");
    let out = "";
    let inList = false;

    const inlineFmt = (s) =>
      s
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");

    for (const raw of lines) {
      const line = raw.trim();
      if (line.startsWith("### ")) {
        if (inList) { out += "</ul>"; inList = false; }
        out += `<h3>${inlineFmt(line.slice(4))}</h3>`;
      } else if (line.startsWith("#### ")) {
        if (inList) { out += "</ul>"; inList = false; }
        out += `<h4>${inlineFmt(line.slice(5))}</h4>`;
      } else if (line.startsWith("- ")) {
        if (!inList) { out += "<ul>"; inList = true; }
        out += `<li>${inlineFmt(line.slice(2))}</li>`;
      } else if (!line) {
        if (inList) { out += "</ul>"; inList = false; }
      } else {
        if (inList) { out += "</ul>"; inList = false; }
        out += `<p>${inlineFmt(line)}</p>`;
      }
    }
    if (inList) out += "</ul>";
    return out;
  }

  function appendMsg(sender, text, isMarkdown = false) {
    const box = $("chat-messages");
    const div = document.createElement("div");
    div.className = `msg ${sender}`;
    if (isMarkdown && sender === "bot") {
      div.innerHTML = renderSimpleMarkdown(text);
    } else {
      div.textContent = text;
    }
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
  }

  async function askAI(text) {
    const q = (text || "").trim();
    if (!q) return;
    appendMsg("user", q);
    $("chat-input").value = "";
    const thinking = appendMsg("bot", "Analyzing market data & generating detailed response…");
    try {
      const res = await api.chat(q);
      thinking.innerHTML = renderSimpleMarkdown(res.reply || "No response received.");
      $("chat-messages").scrollTop = $("chat-messages").scrollHeight;
    } catch (err) {
      thinking.textContent = `Error: ${err.message}`;
    }
  }

  function bindChat() {
    $("chat-fab").addEventListener("click", () => $("chat-drawer").classList.toggle("hidden"));
    $("chat-close").addEventListener("click", () => $("chat-drawer").classList.add("hidden"));
    $("chat-form").addEventListener("submit", (e) => {
      e.preventDefault();
      askAI($("chat-input").value);
    });
    document.querySelectorAll(".chat-chip").forEach((c) =>
      c.addEventListener("click", () => askAI(c.dataset.prompt))
    );
  }

  /* ===== COMMAND PALETTE (Ctrl+K) ===== */
  function openCmd() {
    $("cmd-modal").classList.remove("hidden");
    $("cmd-input").value = "";
    renderCmdResults("");
    $("cmd-input").focus();
  }

  function renderCmdResults(q) {
    const term = q.trim().toLowerCase();
    const pages = [
      { label: "Dashboard Overview", meta: "Page", action: () => setView("dashboard") },
      { label: "Market Scanner", meta: "Page", action: () => setView("scanner") },
      { label: "My Watchlist", meta: "Page", action: () => setView("watchlist") },
      { label: "My Portfolio", meta: "Page", action: () => setView("portfolio") },
      { label: "Open AI Stock Assistant", meta: "Action", action: () => $("chat-drawer").classList.remove("hidden") },
    ];
    const matchedPages = pages.filter((p) => !term || p.label.toLowerCase().includes(term));
    const matchedStocks = state.stocks
      .filter((s) => term && s.symbol.toLowerCase().includes(term))
      .slice(0, 6)
      .map((s) => ({
        label: `${s.symbol} — ${fmtMoney(s.close)}`,
        meta: s.signal,
        action: () => {
          $("scanner-search").value = s.symbol;
          setView("scanner");
          renderScanner();
        },
      }));
    const items = [...matchedPages, ...matchedStocks];
    const box = $("cmd-results");
    box.innerHTML = items.length
      ? items.map((it, i) => `<div class="cmd-item" data-cmd-idx="${i}"><span>${it.label}</span><span class="chip">${it.meta}</span></div>`).join("")
      : `<div class="notif-empty">No matches</div>`;
    box.querySelectorAll("[data-cmd-idx]").forEach((el) =>
      el.addEventListener("click", () => {
        $("cmd-modal").classList.add("hidden");
        items[Number(el.dataset.cmdIdx)].action();
      })
    );
  }

  function bindCmd() {
    $("cmd-trigger").addEventListener("click", openCmd);
    $("cmd-input").addEventListener("input", (e) => renderCmdResults(e.target.value));
    $("cmd-modal").addEventListener("click", (e) => {
      if (e.target.id === "cmd-modal") $("cmd-modal").classList.add("hidden");
    });
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openCmd();
      } else if (e.key === "Escape") {
        $("cmd-modal").classList.add("hidden");
        $("trade-modal").classList.add("hidden");
      }
    });
  }

  /* ===== INIT ===== */
  function init() {
    initTheme();
    bindAuth();
    bindTradeModal();
    bindUpload();
    bindAlerts();
    bindChat();
    bindCmd();

    $("sidebar-toggle").addEventListener("click", () => {
      if (window.innerWidth <= 860) {
        $("sidebar").classList.toggle("mobile-open");
      } else {
        $("sidebar").classList.toggle("collapsed");
        $("main-content").classList.toggle("expanded");
      }
    });

    document.querySelectorAll(".nav-item").forEach((b) =>
      b.addEventListener("click", () => setView(b.dataset.view))
    );
    document.querySelectorAll("[data-jump-view]").forEach((b) =>
      b.addEventListener("click", () => setView(b.dataset.jumpView))
    );

    $("dash-limit").addEventListener("change", renderCurrentViewCharts);
    $("dash-refresh").addEventListener("click", async () => {
      await Promise.all([loadDashboard(), loadScanner(), loadWatchlist(), loadPortfolio()]);
      toast("Market data refreshed", "success");
    });

    $("scanner-search").addEventListener("input", renderScanner);
    $("scanner-sort").addEventListener("change", renderScanner);
    document.querySelectorAll("#signal-pills .filter-pill").forEach((p) =>
      p.addEventListener("click", () => {
        state.signalFilter = p.dataset.signal;
        document.querySelectorAll("#signal-pills .filter-pill").forEach((x) =>
          x.classList.toggle("active", x === p)
        );
        renderScanner();
      })
    );

    // Boot session
    if (api.getToken()) {
      enterApp();
    } else {
      showAuth();
    }

    // Gentle auto-refresh for alerts every 30s
    setInterval(() => {
      if (api.getToken()) loadAlerts();
    }, 30000);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
