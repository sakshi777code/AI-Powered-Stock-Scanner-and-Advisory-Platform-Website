/* StockAI Pro — API Client (Vanilla ES6+) */
window.StockAPI = (() => {
  const BASE = window.location.port === "8000" ? "" : "http://127.0.0.1:8000";

  function getToken() {
    return localStorage.getItem("stockai_token") || localStorage.getItem("token");
  }

  function setSession(token, user) {
    if (token) {
      localStorage.setItem("stockai_token", token);
      localStorage.setItem("token", token);
    }
    if (user) {
      localStorage.setItem("stockai_user", JSON.stringify(user));
    }
  }

  function clearSession() {
    localStorage.removeItem("stockai_token");
    localStorage.removeItem("token");
    localStorage.removeItem("stockai_user");
  }

  function getCachedUser() {
    try {
      return JSON.parse(localStorage.getItem("stockai_user") || "null");
    } catch {
      return null;
    }
  }

  async function request(path, method = "GET", body = null, isFormData = false) {
    const headers = {};
    const token = getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
    if (body && !isFormData) headers["Content-Type"] = "application/json";

    const res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
    });

    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const err = await res.json();
        msg = err.detail || err.message || msg;
      } catch {}
      throw new Error(msg);
    }

    const ct = res.headers.get("content-type") || "";
    return ct.includes("application/json") ? res.json() : res.text();
  }

  return {
    BASE,
    getToken,
    setSession,
    clearSession,
    getCachedUser,
    register: (data) => request("/auth/register", "POST", data),
    verifyOtp: (data) => request("/auth/verify-otp", "POST", data),
    login: (data) => request("/auth/login", "POST", data),
    me: () => request("/auth/me"),
    dashboardSummary: () => request("/dashboard/summary"),
    scannerTable: () => request("/analytics/stocks/table"),
    watchlistEnriched: () => request("/market/watchlist/enriched"),
    toggleWatchlist: (symbol) =>
      request(`/market/watchlist/toggle?symbol=${encodeURIComponent(symbol)}`, "POST"),
    removeWatchlist: (symbol) =>
      request(`/market/watchlist/remove/${encodeURIComponent(symbol)}`, "DELETE"),
    candles: (symbol) => request(`/market/candles/${encodeURIComponent(symbol)}`),
    portfolio: () => request("/portfolio"),
    buy: (symbol, qty, price) =>
      request("/portfolio/buy", "POST", { symbol, qty, price }),
    sell: (symbol, qty) =>
      request(`/portfolio/sell?symbol=${encodeURIComponent(symbol)}&quantity=${encodeURIComponent(qty)}`, "POST"),
    alerts: () => request("/alerts/"),
    createAlert: (symbol, message) =>
      request("/alerts/create", "POST", { symbol, message }),
    scanAlerts: () => request("/alerts/scan", "POST"),
    readAlert: (id) => request(`/alerts/read/${id}`, "POST"),
    deleteAlert: (id) => request(`/alerts/${id}`, "DELETE"),
    readAllAlerts: () => request("/alerts/read-all", "POST"),
    clearAlerts: () => request("/alerts/clear", "DELETE"),
    uploadFile: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/files/upload", "POST", fd, true);
    },
    chat: (message) => request("/ai/chat/simple", "POST", { message }),
  };
})();
