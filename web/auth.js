"use strict";
// Login with Supabase Auth: Google + email/password. No SDK, no third-party script (the CSP forbids
// it): plain fetch() to the Supabase Auth REST API, whose origin the server adds to connect-src.
// Same rules as app.js: textContent only, no inline styles.
// The session lives in localStorage. Exposed as window.TPAuth for app.js.

(() => {
  const STORE = "tp_session";
  const $ = (id) => document.getElementById(id);
  let cfg = { enabled: false, required: false };
  let session = null;
  let mode = "signin"; // signin | signup | recovery

  // ---------- session storage ----------
  function load() {
    try { session = JSON.parse(localStorage.getItem(STORE) || "null"); } catch (_) { session = null; }
  }
  function save(s) {
    session = s;
    try { s ? localStorage.setItem(STORE, JSON.stringify(s)) : localStorage.removeItem(STORE); } catch (_) { /* private mode */ }
    renderNav();
  }
  function fromTokens(t) {
    if (!t || !t.access_token) return null;
    const expiresIn = Number(t.expires_in) || 3600;
    return { access_token: t.access_token, refresh_token: t.refresh_token || "",
             expires_at: Number(t.expires_at) || Math.floor(Date.now() / 1000) + expiresIn };
  }
  function claims() {
    if (!session) return {};
    try {
      const part = session.access_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
      return JSON.parse(atob(part));
    } catch (_) { return {}; }
  }

  // ---------- Supabase Auth REST ----------
  async function gotrue(path, body, token) {
    const headers = { "Content-Type": "application/json", apikey: cfg.key };
    if (token) headers.Authorization = "Bearer " + token;
    const response = await fetch(cfg.url + "/auth/v1" + path, {
      method: body === undefined ? "GET" : (path === "/user" ? "PUT" : "POST"),
      headers, body: body === undefined ? undefined : JSON.stringify(body),
    });
    let data = {};
    try { data = await response.json(); } catch (_) { /* empty body */ }
    if (!response.ok) {
      const msg = data.error_description || data.msg || data.message || data.error || "Login failed";
      throw new Error(String(msg).slice(0, 200));
    }
    return data;
  }
  const here = () => window.location.origin + window.location.pathname;

  async function token() {
    if (!session) return null;
    if (session.expires_at - 60 > Date.now() / 1000) return session.access_token;
    try {
      save(fromTokens(await gotrue("/token?grant_type=refresh_token", { refresh_token: session.refresh_token })));
    } catch (_) { save(null); }
    return session ? session.access_token : null;
  }

  // ---------- returning from Google / email links ----------
  function readRedirect() {
    if (!window.location.hash || window.location.hash.length < 2) return;
    const params = new URLSearchParams(window.location.hash.slice(1));
    if (!params.has("access_token") && !params.has("error")) return;
    history.replaceState(null, "", window.location.pathname + window.location.search);
    if (params.has("error")) {
      open("signin", params.get("error_description") || "Sign-in was cancelled.");
      return;
    }
    save(fromTokens(Object.fromEntries(params)));
    if (params.get("type") === "recovery") open("recovery");
  }

  // ---------- UI ----------
  function renderNav() {
    const btn = $("auth-button");
    if (!btn) return;
    btn.hidden = !cfg.enabled;
    btn.textContent = session ? "Sign out" : "Sign in";
    const who = $("auth-user");
    who.hidden = !session;
    who.textContent = session ? (claims().email || "Signed in") : "";
  }

  function setMode(next, message, ok) {
    mode = next;
    const signup = mode === "signup", recovery = mode === "recovery";
    $("auth-title").textContent = recovery ? "Set a new password" : signup ? "Create your account" : "Sign in";
    $("auth-google").hidden = recovery;
    $("auth-or").hidden = recovery;
    $("auth-email").hidden = recovery;
    $("auth-email").required = !recovery;
    $("auth-password").autocomplete = signup || recovery ? "new-password" : "current-password";
    $("auth-submit").textContent = recovery ? "Save password" : signup ? "Create account" : "Sign in";
    $("auth-toggle").hidden = recovery;
    $("auth-toggle").textContent = signup ? "Have an account? Sign in" : "No account? Create one";
    $("auth-forgot").hidden = signup || recovery;
    const msg = $("auth-msg");
    msg.textContent = message || "";
    msg.hidden = !message;
    msg.className = ok ? "auth-ok" : "error";
  }

  function open(next = "signin", message, ok) {
    if (!cfg.enabled) return;
    setMode(next, message, ok);
    const dialog = $("auth-dialog");
    if (!dialog.open) dialog.showModal();
  }
  function close() { $("auth-dialog").close(); }

  async function submit(event) {
    event.preventDefault();
    const email = $("auth-email").value.trim();
    const password = $("auth-password").value;
    const button = $("auth-submit");
    button.disabled = true;
    try {
      if (mode === "recovery") {
        await gotrue("/user", { password }, await token());
        close();
      } else if (mode === "signup") {
        const data = await gotrue("/signup?redirect_to=" + encodeURIComponent(here()), { email, password });
        const s = fromTokens(data);
        if (s) { save(s); close(); }
        else setMode("signin", "Check your inbox and click the link to confirm your email.", true);
      } else {
        save(fromTokens(await gotrue("/token?grant_type=password", { email, password })));
        close();
      }
      $("auth-form").reset();
    } catch (err) {
      setMode(mode, err.message);
    } finally {
      button.disabled = false;
    }
  }

  async function forgot() {
    const email = $("auth-email").value.trim();
    if (!email) { setMode("signin", "Type your email first, then click “Forgot password?”."); return; }
    try {
      await gotrue("/recover?redirect_to=" + encodeURIComponent(here()), { email });
      setMode("signin", "If that email has an account, a reset link is on its way.", true);
    } catch (err) { setMode("signin", err.message); }
  }

  function google() {
    window.location.assign(cfg.url + "/auth/v1/authorize?provider=google&redirect_to=" + encodeURIComponent(here()));
  }

  async function signOut() {
    const t = session && session.access_token;
    save(null);
    if (t) { try { await gotrue("/logout", {}, t); } catch (_) { /* already gone */ } }
  }

  async function init() {
    try {
      const response = await fetch("/api/auth-config");
      if (response.ok) cfg = await response.json();
    } catch (_) { /* login stays off */ }
    if (!cfg.enabled) return;
    load();
    readRedirect();
    renderNav();
    $("auth-button").addEventListener("click", () => (session ? signOut() : open("signin")));
    $("auth-form").addEventListener("submit", submit);
    $("auth-google").addEventListener("click", google);
    $("auth-toggle").addEventListener("click", () => setMode(mode === "signup" ? "signin" : "signup"));
    $("auth-forgot").addEventListener("click", forgot);
    $("auth-close").addEventListener("click", close);
  }

  window.TPAuth = {
    token,
    // Called by app.js when the API answers 401.
    requireLogin: (message) => { save(null); open("signin", message); },
    ready: init(),
  };
})();
