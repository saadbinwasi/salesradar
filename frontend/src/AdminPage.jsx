import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import CategoryTree from "./CategoryTree.jsx";

/* SaleRadar admin dashboard.
   Backend ke /api/admin/* endpoints use karta hai (X-Admin-Key header). */

const KEY_STORAGE = "saleradar-admin-key";

const STATUS_META = {
  ok: { label: "OK", tone: "good" },
  partial: { label: "Partial", tone: "warn" },
  no_update: { label: "No update", tone: "warn" },
  rejected_drop: { label: "Rejected (drop)", tone: "bad" },
  failed: { label: "Failed", tone: "bad" },
  running: { label: "Running", tone: "info" },
};

function statusMeta(status) {
  return STATUS_META[status] || { label: status || "Unknown", tone: "warn" };
}

function formatCountdown(totalSeconds) {
  if (totalSeconds === null || totalSeconds === undefined) return "—";
  const s = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(h)}:${pad(m)}:${pad(sec)}`;
}

function formatTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  if (seconds < 60) return `${seconds}s`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}m ${s}s`;
}

function sumCounts(obj) {
  if (!obj) return null;
  const values = Object.values(obj).filter((v) => typeof v === "number");
  return values.length ? values.reduce((a, b) => a + b, 0) : null;
}

function logNameFor(run, step) {
  const id = step.step;
  if (!id) return null;
  if (id === "catalog") return `${run.run_id}-build_catalog.log`;
  if (String(id).endsWith(".py")) {
    return `${run.run_id}-${String(id).replace(/\.py$/, "")}.log`;
  }
  return null;
}

function Badge({ status }) {
  const meta = statusMeta(status);
  return <span className={`adm-badge ${meta.tone}`}>{meta.label}</span>;
}

export default function AdminPage({ apiBase }) {
  const [adminKey, setAdminKey] = useState(() => {
    try {
      return sessionStorage.getItem(KEY_STORAGE) || "";
    } catch {
      return "";
    }
  });
  const [keyInput, setKeyInput] = useState("");
  const [loginError, setLoginError] = useState("");

  const [status, setStatus] = useState(null);
  const [brands, setBrands] = useState(null);
  const [runs, setRuns] = useState([]);
  const [removed, setRemoved] = useState({ total: 0, products: [] });
  const [removedBrand, setRemovedBrand] = useState("");
  const [loadError, setLoadError] = useState("");

  const [clockOffset, setClockOffset] = useState(0);
  const [tick, setTick] = useState(0);

  const [openRun, setOpenRun] = useState(null);
  const [logView, setLogView] = useState(null); // {name, lines, error, live}
  const logTimer = useRef(null);

  const headers = useMemo(() => ({ "X-Admin-Key": adminKey }), [adminKey]);

  const logout = useCallback(() => {
    try {
      sessionStorage.removeItem(KEY_STORAGE);
    } catch {
      /* ignore */
    }
    setAdminKey("");
    setStatus(null);
  }, []);

  const api = useCallback(
    async (path) => {
      const res = await fetch(`${apiBase}${path}`, { headers });
      if (res.status === 401) {
        const error = new Error("unauthorized");
        error.code = 401;
        throw error;
      }
      if (!res.ok) throw new Error(`API ${res.status}`);
      return res.json();
    },
    [apiBase, headers]
  );

  const [coverage, setCoverage] = useState([]);
  const [showRemoved, setShowRemoved] = useState(false);

  const loadCoverage = useCallback(async () => {
    try {
      const data = await api("/api/admin/coverage");
      setCoverage(data.reports || []);
    } catch (error) {
      if (error.code === 401) logout();
    }
  }, [api, logout]);

  useEffect(() => {
    if (adminKey) loadCoverage();
  }, [adminKey, loadCoverage]);

  /* ---------- login ---------- */
  async function handleLogin(event) {
    event.preventDefault();
    setLoginError("");
    const candidate = keyInput.trim();
    if (!candidate) return;

    try {
      const res = await fetch(`${apiBase}/api/admin/status`, {
        headers: { "X-Admin-Key": candidate },
      });
      if (res.status === 401) {
        setLoginError("Galat admin key.");
        return;
      }
      if (!res.ok) {
        setLoginError(`Server error (${res.status}).`);
        return;
      }
      try {
        sessionStorage.setItem(KEY_STORAGE, candidate);
      } catch {
        /* ignore */
      }
      setAdminKey(candidate);
      setKeyInput("");
    } catch {
      setLoginError("Backend se connect nahi ho paya. FastAPI chal raha hai?");
    }
  }

  /* ---------- status polling ---------- */
  const loadStatus = useCallback(async () => {
    try {
      const data = await api("/api/admin/status");
      setStatus(data);
      setClockOffset(Date.parse(data.server_time) - Date.now());
      setLoadError("");
    } catch (error) {
      if (error.code === 401) logout();
      else setLoadError("Status load nahi hua. Backend check karo.");
    }
  }, [api, logout]);

  const loadSlow = useCallback(async () => {
    try {
      const [b, r] = await Promise.all([
        api("/api/admin/brands"),
        api("/api/admin/runs?limit=15"),
      ]);
      setBrands(b);
      setRuns(r.runs || []);
    } catch (error) {
      if (error.code === 401) logout();
    }
  }, [api, logout]);

  const loadRemoved = useCallback(
    async (reset = true, offset = 0) => {
      try {
        const params = new URLSearchParams({ limit: "50", offset: String(offset) });
        if (removedBrand) params.set("brand", removedBrand);
        const data = await api(`/api/admin/removed-products?${params}`);
        setRemoved((current) =>
          reset
            ? data
            : { total: data.total, products: [...current.products, ...data.products] }
        );
      } catch (error) {
        if (error.code === 401) logout();
      }
    },
    [api, logout, removedBrand]
  );

  useEffect(() => {
    if (!adminKey) return undefined;
    loadStatus();
    loadSlow();
    const fast = setInterval(loadStatus, status?.running ? 4000 : 15000);
    const slow = setInterval(loadSlow, 30000);
    return () => {
      clearInterval(fast);
      clearInterval(slow);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [adminKey, status?.running]);

  useEffect(() => {
    if (adminKey) loadRemoved(true);
  }, [adminKey, removedBrand, loadRemoved]);

  useEffect(() => {
    const timer = setInterval(() => setTick((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  /* ---------- logs ---------- */
  const fetchLog = useCallback(
    async (name, live) => {
      try {
        const data = await api(`/api/admin/log/${encodeURIComponent(name)}?tail=300`);
        setLogView({ name, lines: data.lines, error: "", live });
      } catch (error) {
        if (error.code === 401) logout();
        else setLogView({ name, lines: [], error: "Log nahi mila.", live: false });
      }
    },
    [api, logout]
  );

  function openLog(name, live = false) {
    clearInterval(logTimer.current);
    fetchLog(name, live);
    if (live) logTimer.current = setInterval(() => fetchLog(name, true), 4000);
  }

  function closeLog() {
    clearInterval(logTimer.current);
    setLogView(null);
  }

  useEffect(() => () => clearInterval(logTimer.current), []);

  /* ---------- derived ---------- */
  const secondsLeft = useMemo(() => {
    if (!status?.next_run_at) return null;
    const target = Date.parse(status.next_run_at);
    if (Number.isNaN(target)) return null;
    return Math.max(0, (target - (Date.now() + clockOffset)) / 1000);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.next_run_at, clockOffset, tick]);

  const progress =
    status?.steps_total > 0
      ? Math.round(((status.steps_done || 0) / status.steps_total) * 100)
      : 0;

  const failingScrapers = (brands?.scrapers || []).filter(
    (s) => s.last && s.last.status !== "ok"
  );

  /* ---------- login screen ---------- */
  if (!adminKey) {
    return (
      <div className="adm-shell">
        <AdminStyles />
        <form className="adm-login" onSubmit={handleLogin}>
          <h1>SaleRadar Admin</h1>
          <p>Admin key daalo (backend/.env mein ADMIN_KEY).</p>
          <input
            type="password"
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
            placeholder="Admin key"
            autoFocus
          />
          {loginError && <div className="adm-error">{loginError}</div>}
          <button type="submit">Login</button>
          <a href="#/">← Website par wapas</a>
        </form>
      </div>
    );
  }

  const runnerLabel = !status
    ? "Loading…"
    : status.running
      ? "Scan chal raha hai"
      : status.runner_alive
        ? "Runner chal raha hai"
        : "Runner band hai";
  const runnerTone = !status
    ? "warn"
    : status.running
      ? "info"
      : status.runner_alive
        ? "good"
        : "bad";

  return (
    <div className="adm-shell">
      <AdminStyles />

      <header className="adm-top">
        <div>
          <h1>SaleRadar Admin</h1>
          <p>Scanner, brands aur removed products ek jagah.</p>
        </div>
        <div className="adm-top-actions">
          <a href="#/">Website</a>
          <button type="button" onClick={logout}>
            Logout
          </button>
        </div>
      </header>

      {loadError && <div className="adm-error">{loadError}</div>}

      {/* ---- summary cards ---- */}
      <section className="adm-cards">
        <div className="adm-card">
          <span className="adm-label">Runner</span>
          <strong className={`adm-dot ${runnerTone}`}>{runnerLabel}</strong>
          <small>
            {status?.interval_hours
              ? `Har ${status.interval_hours} ghante mein`
              : "Loop mode mein start karo: python runner.py"}
          </small>
        </div>

        <div className="adm-card">
          <span className="adm-label">Agla scan</span>
          <strong className="adm-big">
            {status?.running
              ? "Abhi chal raha hai"
              : status?.runner_alive
                ? formatCountdown(secondsLeft)
                : "—"}
          </strong>
          <small>{status?.next_run_at ? formatTime(status.next_run_at) : "Schedule nahi hai"}</small>
        </div>

        <div className="adm-card">
          <span className="adm-label">Pichla run</span>
          <strong>
            {status?.last_run_overall ? (
              <Badge status={status.last_run_overall} />
            ) : (
              "—"
            )}
          </strong>
          <small>{formatTime(status?.last_run_at)}</small>
        </div>

        <div className="adm-card">
          <span className="adm-label">Tracked products</span>
          <strong className="adm-big">{status?.tracked_active ?? "—"}</strong>
          <small>{status?.tracked_removed ?? 0} removed</small>
        </div>
      </section>

      {/* ---- live progress ---- */}
      {status?.running && (
        <section className="adm-panel">
          <div className="adm-panel-head">
            <h2>Live progress</h2>
            <span>
              Step {Math.min((status.steps_done || 0) + 1, status.steps_total || 1)} /{" "}
              {status.steps_total || "?"}
            </span>
          </div>
          <div className="adm-progress">
            <div style={{ width: `${progress}%` }} />
          </div>
          <p className="adm-current">
            <strong>{status.current_step || "Starting…"}</strong>
          </p>
          {status.current_line && <code className="adm-line">{status.current_line}</code>}
          {status.current_log && (
            <button
              type="button"
              className="adm-link"
              onClick={() => openLog(status.current_log, true)}
            >
              Live log dekho
            </button>
          )}
        </section>
      )}

      {/* ---- failures ---- */}
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Failed / problem wale brands</h2>
          <span>{failingScrapers.length} issue</span>
        </div>
        {!brands ? (
          <p className="adm-muted">Loading…</p>
        ) : failingScrapers.length === 0 ? (
          <p className="adm-ok">Sab scrapers ka pichla run theek raha.</p>
        ) : (
          <div className="adm-fail-list">
            {failingScrapers.map((s) => (
              <div key={s.label} className="adm-fail">
                <div className="adm-fail-head">
                  <strong>{s.label}</strong>
                  <Badge status={s.last.status} />
                </div>
                <p>{s.last.error || "Koi detail nahi."}</p>
                <small>
                  Pichli kamyabi: {formatTime(s.last_ok_at)} · run {formatTime(s.last.at)}
                </small>
              </div>
            ))}
          </div>
        )}
      </section>

      <CategoryTree apiBase={apiBase} headers={headers} />

      {/* ---- scrapers table ---- */}
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Scrapers</h2>
          <span>Pichla natija</span>
        </div>
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th>Scraper</th>
                <th>Status</th>
                <th>Products (purane → naye)</th>
                <th>Time</th>
                <th>Pichli kamyabi</th>
              </tr>
            </thead>
            <tbody>
              {(brands?.scrapers || []).map((s) => {
                const oldTotal = sumCounts(s.last?.old_counts);
                const newTotal = sumCounts(s.last?.products);
                return (
                  <tr key={s.label}>
                    <td>{s.label}</td>
                    <td>
                      <Badge status={s.last?.status} />
                    </td>
                    <td>
                      {oldTotal === null && newTotal === null
                        ? "—"
                        : `${oldTotal ?? "?"} → ${newTotal ?? "?"}`}
                    </td>
                    <td>{formatDuration(s.last?.duration_seconds)}</td>
                    <td>{formatTime(s.last_ok_at)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* ---- products per brand ---- */}
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Brand-wise products</h2>
          <span>Tracking se</span>
        </div>
        {!brands || brands.brand_counts.length === 0 ? (
          <p className="adm-muted">
            Abhi tracking data nahi hai. Poora run chalne par yahan aa jayega.
          </p>
        ) : (
          <div className="adm-chips">
            {brands.brand_counts.map((b) => (
              <button
                type="button"
                key={b.brand}
                className={`adm-chip ${removedBrand === b.brand ? "on" : ""}`}
                onClick={() => setRemovedBrand(removedBrand === b.brand ? "" : b.brand)}
                title="Removed products is brand ke filter karo"
              >
                {b.brand}
                <b>{b.active}</b>
                {b.removed > 0 && <em>−{b.removed}</em>}
              </button>
            ))}
          </div>
        )}
      </section>

      {/* ---- removed products ---- */}
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Sale se hataye gaye products</h2>
          <span>
            {removed.total} total{removedBrand ? ` · ${removedBrand}` : ""}
            {showRemoved && (
              <button
                type="button"
                className="adm-more"
                style={{ marginLeft: 10 }}
                onClick={() => setShowRemoved(false)}
              >
                Band karo
              </button>
            )}
          </span>
        </div>
        {!showRemoved ? (
          <button type="button" className="adm-more" onClick={() => setShowRemoved(true)}>
            Hataye gaye products ki list dikhao ({removed.total})
          </button>
        ) : removed.products.length === 0 ? (
          <p className="adm-muted">
            Abhi koi product removed nahi hua. Product tab removed hota hai jab wo
            lagataar 2 successful scans mein gayab ho.
          </p>
        ) : (
          <>
            <div className="adm-table-wrap">
              <table className="adm-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Brand</th>
                    <th>Aakhri price</th>
                    <th>Aakhri baar dikha</th>
                    <th>Removed</th>
                  </tr>
                </thead>
                <tbody>
                  {removed.products.map((p) => (
                    <tr key={`${p.brand}|${p.product_url}`}>
                      <td>
                        <a href={p.product_url} target="_blank" rel="noreferrer">
                          {p.title || p.product_url}
                        </a>
                      </td>
                      <td>{p.brand}</td>
                      <td>
                        {p.price != null ? `Rs ${Number(p.price).toLocaleString()}` : "—"}
                      </td>
                      <td>{formatTime(p.last_seen)}</td>
                      <td>{formatTime(p.removed_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {removed.products.length < removed.total && (
              <button
                type="button"
                className="adm-more"
                onClick={() => loadRemoved(false, removed.products.length)}
              >
                Aur dikhao ({removed.total - removed.products.length} baqi)
              </button>
            )}
          </>
        )}
      </section>

      <CoverageSection reports={coverage} />

      {/* ---- history ---- */}
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Run history</h2>
          <span>Pichle {runs.length} runs</span>
        </div>
        {runs.length === 0 ? (
          <p className="adm-muted">Abhi koi run record nahi hua.</p>
        ) : (
          <div className="adm-runs">
            {runs.map((run) => {
              const open = openRun === run.run_id;
              return (
                <div key={run.run_id} className="adm-run">
                  <button
                    type="button"
                    className="adm-run-head"
                    onClick={() => setOpenRun(open ? null : run.run_id)}
                  >
                    <span>{formatTime(run.started_at)}</span>
                    <Badge status={run.overall} />
                    <span>{formatDuration(run.duration_seconds)}</span>
                    <span className="adm-muted">{run.steps?.length || 0} steps</span>
                    <span className="adm-caret">{open ? "▾" : "▸"}</span>
                  </button>
                  {open && (
                    <div className="adm-steps">
                      {(run.steps || []).map((step, index) => {
                        const logName = logNameFor(run, step);
                        return (
                          <div key={index} className="adm-step">
                            <div className="adm-step-main">
                              <strong>{step.label}</strong>
                              <Badge status={step.status} />
                              <span className="adm-muted">
                                {formatDuration(step.duration_seconds)}
                              </span>
                              {logName && (
                                <button
                                  type="button"
                                  className="adm-link"
                                  onClick={() => openLog(logName)}
                                >
                                  Log
                                </button>
                              )}
                            </div>
                            {step.error && <p className="adm-step-error">{step.error}</p>}
                            {step.tracking && !step.tracking.error && (
                              <small className="adm-muted">
                                Naye: {step.tracking.new} · Removed: {step.tracking.removed}
                                {step.tracking.returned
                                  ? ` · Wapas aaye: ${step.tracking.returned}`
                                  : ""}
                              </small>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* ---- log modal ---- */}
      {logView && (
        <div className="adm-modal" onClick={closeLog}>
          <div className="adm-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="adm-panel-head">
              <h2>{logView.name}</h2>
              <button type="button" onClick={closeLog}>
                Band karo
              </button>
            </div>
            {logView.live && <small className="adm-muted">Har 4 second mein refresh…</small>}
            {logView.error ? (
              <p className="adm-error">{logView.error}</p>
            ) : (
              <pre className="adm-log">{logView.lines.join("\n") || "(khali)"}</pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

const COVERAGE_REASONS = {
  sold_out: "Sold out",
  deleted_by_brand: "Brand ne hata diya",
  left_sale_collections: "Sale se nikal gaya",
  not_in_sale_collections: "Sale list mein nahi (wajah maloom nahi)",
  lookup_failed: "Check nahi ho saka",
  not_discounted: "Discount khatam",
  discount_ended: "Discount khatam (ab sale par nahi)",
  no_category: "Category nahi mili",
  discarded_home: "Home textile (discard)",
};

function covReason(reason) {
  return COVERAGE_REASONS[reason] || reason || "—";
}

function CoverageBrand({ report }) {
  const base = String(report.base_url || "").replace(/\/$/, "");
  const byCol = report.by_collection || {};
  const pageCounts = report.page_counts || {};
  const handles = Object.keys(pageCounts).length ? Object.keys(pageCounts) : Object.keys(byCol);
  const home = report.discarded_home || { count: 0, items: [] };
  const dropped = report.dropped || [];
  const status = report.by_status || {};
  const genders = Object.entries(report.by_gender || {}).sort(
    (a, b) => b[1].official - a[1].official
  );
  const cats = Object.entries(report.by_category || {}).sort((a, b) =>
    a[0].localeCompare(b[0])
  );
  const reasonCount = {};
  dropped.forEach((d) => {
    reasonCount[d.reason] = (reasonCount[d.reason] || 0) + 1;
  });

  const homeN = home.count || 0;
  const soldOut = status.sold_out || 0;
  const rest = Math.max(0, report.official_total - homeN - soldOut - report.ours_total);
  const ok = rest === 0;
  const stamp = String(report.generated_at || "").slice(0, 16).replace("T", " ");

  return (
    <section className="adm-panel adm-cov">
      <div className="adm-panel-head">
        <h2>{report.brand}: official site vs SaleRadar</h2>
        <span>{stamp} UTC</span>
      </div>

      <div className={`adm-cov-verdict ${ok ? "good" : "warn"}`}>
        {ok
          ? "Sab theek hai: jo products sale par hain wo sab hamari site par hain."
          : `${rest} products ka masla hai (discount nahi ya category nahi mili). Tafseel mein dekho.`}
      </div>

      <div className="adm-cov-flow">
        <div className="adm-cov-box">
          <b>{report.official_total}</b>
          <span>Site par kul products</span>
        </div>
        <div className="adm-cov-op">−</div>
        <div className="adm-cov-box grey">
          <b>{homeN}</b>
          <span>Bedsheet / home (hum nahi lete)</span>
        </div>
        <div className="adm-cov-op">−</div>
        <div className="adm-cov-box red">
          <b>{soldOut}</b>
          <span>Sold out</span>
        </div>
        {rest > 0 && (
          <>
            <div className="adm-cov-op">−</div>
            <div className="adm-cov-box">
              <b>{rest}</b>
              <span>Baqi (masla)</span>
            </div>
          </>
        )}
        <div className="adm-cov-op">=</div>
        <div className="adm-cov-box green">
          <b>{report.ours_total}</b>
          <span>Hamari site par</span>
        </div>
      </div>

      <div className="adm-cov-cards">
        {genders.map(([name, v]) => {
          const diff = v.official - v.ours;
          return (
            <div className="adm-cov-card" key={name}>
              <span className="adm-label">{name}</span>
              <b>{v.ours}</b>
              <span className="adm-muted">
                {v.official} site par{diff > 0 ? ` · ${diff} kam` : ""}
              </span>
            </div>
          );
        })}
      </div>

      <details>
        <summary>Tafseel dekhein (pages ke links, categories, gum hue products)</summary>

        <h3 className="adm-sub">Pages: link kholo aur ITEMS ka number milao</h3>
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th>Page</th>
                <th>Link</th>
                <th>Page par ginti</th>
                <th>Hamare mein (is page se pehli baar mile)</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {handles.map((h) => {
                const col = byCol[h] || {};
                const isMain = h === report.main_collection;
                return (
                  <tr key={h}>
                    <td>{isMain ? "Main Winter Sale page" : h}</td>
                    <td>
                      <a href={`${base}/collections/${h}`} target="_blank" rel="noreferrer">
                        /collections/{h}
                      </a>
                    </td>
                    <td className="adm-num">{pageCounts[h] ?? "—"}</td>
                    <td className="adm-num">{col.ours ?? 0}</td>
                    <td>
                      {isMain
                        ? `${col.home || 0} home textile discard hue`
                        : "sirf wahi jo pehle kisi page par nahi aaye"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="adm-muted">
          Ek product kai pages par ho sakta hai, isliye pages ki ginti jodne par kul se zyada banti hai.
          Site live badalti rehti hai, thoda farq normal hai.
        </p>

        <h3 className="adm-sub">Category-wise ({cats.length})</h3>
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th>Gender / Category</th>
                <th>Site par</th>
                <th>Hamare mein</th>
                <th>Farq</th>
              </tr>
            </thead>
            <tbody>
              {cats.map(([name, v]) => {
                const diff = v.official - v.ours;
                return (
                  <tr key={name}>
                    <td>{name}</td>
                    <td className="adm-num">{v.official}</td>
                    <td className="adm-num">{v.ours}</td>
                    <td className={`adm-num ${diff > 0 ? "adm-diff-bad" : ""}`}>{diff}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <details>
          <summary>
            Pichhle run mein the, ab nahi ({dropped.length}) · naye: {report.new_count}
            {Object.keys(reasonCount).length > 0 &&
              " · " +
                Object.entries(reasonCount)
                  .map(([k, n]) => `${covReason(k)}: ${n}`)
                  .join(", ")}
          </summary>
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Wajah</th>
                </tr>
              </thead>
              <tbody>
                {dropped.slice(0, 300).map((d, i) => (
                  <tr key={`${d.url}|${i}`}>
                    <td>
                      <a href={d.url} target="_blank" rel="noreferrer">
                        {d.title || d.url}
                      </a>
                    </td>
                    <td>{covReason(d.reason)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {dropped.length > 300 && (
            <p className="adm-muted">Pehle 300 dikhaye, baqi {dropped.length - 300} hain.</p>
          )}
        </details>

        <details>
          <summary>Discard hua home textile ({homeN})</summary>
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Product</th>
                </tr>
              </thead>
              <tbody>
                {(home.items || []).slice(0, 300).map((d, i) => (
                  <tr key={`${d.url}|${i}`}>
                    <td>
                      <a href={d.url} target="_blank" rel="noreferrer">
                        {d.title || d.url}
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(home.items || []).length > 300 && (
            <p className="adm-muted">
              Pehle 300 dikhaye, baqi {(home.items || []).length - 300} hain.
            </p>
          )}
        </details>
      </details>
    </section>
  );
}

function CoverageSection({ reports }) {
  if (!reports || reports.length === 0) {
    return (
      <section className="adm-panel">
        <div className="adm-panel-head">
          <h2>Coverage check</h2>
        </div>
        <p className="adm-muted">
          Abhi koi coverage report nahi. Scraper ka agla run report banayega.
        </p>
      </section>
    );
  }
  return (
    <>
      {reports.map((r) => (
        <CoverageBrand key={r.brand} report={r} />
      ))}
    </>
  );
}

function AdminStyles() {
  return (
    <style>{`
      .adm-shell{--bg:#f6f7f9;--card:#fff;--ink:#101828;--muted:#667085;--line:#e4e7ec;--accent:#3b4a6b;
        --good:#067647;--good-bg:#ecfdf3;--warn:#b54708;--warn-bg:#fffaeb;--bad:#b42318;--bad-bg:#fef3f2;--info:#175cd3;--info-bg:#eff8ff;
        min-height:100vh;background:var(--bg);color:var(--ink);padding:28px 20px 60px;
        font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1100px;margin:0 auto}
      .adm-shell *{box-sizing:border-box}
      .adm-shell h1{font-size:24px;margin:0 0 4px}
      .adm-shell h2{font-size:16px;margin:0}
      .adm-shell p{margin:0}
      .adm-top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:22px}
      .adm-top p{color:var(--muted);font-size:14px}
      .adm-top-actions{display:flex;gap:10px;align-items:center}
      .adm-top-actions a,.adm-login a{color:var(--accent);font-size:14px;text-decoration:none;font-weight:500}
      .adm-shell button{font:inherit;cursor:pointer}
      .adm-top-actions button,.adm-modal-card button{border:1px solid var(--line);background:#fff;border-radius:8px;padding:7px 12px;font-size:13px;font-weight:600}
      .adm-login{max-width:360px;margin:12vh auto 0;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:28px;display:flex;flex-direction:column;gap:12px}
      .adm-login p{color:var(--muted);font-size:14px}
      .adm-login input{border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:15px}
      .adm-login button{background:var(--accent);color:#fff;border:0;border-radius:8px;padding:10px;font-weight:600}
      .adm-error{background:var(--bad-bg);color:var(--bad);border-radius:8px;padding:10px 12px;font-size:14px;margin-bottom:14px}
      .adm-login .adm-error{margin:0}
      .adm-cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}
      .adm-card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;display:flex;flex-direction:column;gap:6px}
      .adm-label{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;font-weight:600}
      .adm-num{text-align:right;font-variant-numeric:tabular-nums}
      .adm-diff-bad{color:var(--bad);font-weight:600}
      .adm-sub{font-size:14px;margin:18px 0 8px}
      .adm-cov details{margin-top:14px}
      .adm-cov summary{cursor:pointer;font-weight:600;font-size:14px}
      .adm-cov-verdict{border-radius:10px;padding:12px 14px;font-size:15px;font-weight:600;margin-bottom:14px}
      .adm-cov-verdict.good{background:var(--good-bg);color:var(--good)}
      .adm-cov-verdict.warn{background:var(--warn-bg);color:var(--warn)}
      .adm-cov-flow{display:flex;align-items:stretch;gap:8px;flex-wrap:wrap;margin-bottom:14px}
      .adm-cov-box{flex:1 1 120px;border:1px solid var(--line);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:4px;background:#fff}
      .adm-cov-box b{font-size:24px}
      .adm-cov-box span{font-size:12px;color:var(--muted)}
      .adm-cov-box.green{background:var(--good-bg);border-color:transparent}
      .adm-cov-box.red{background:var(--bad-bg);border-color:transparent}
      .adm-cov-box.grey{background:#f2f4f7}
      .adm-cov-op{align-self:center;font-size:22px;color:var(--muted)}
      .adm-cov-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:6px}
      .adm-cov-card{border:1px solid var(--line);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:4px;background:#fff}
      .adm-cov-card b{font-size:22px}
      .adm-card strong{font-size:15px}
      .adm-card .adm-big{font-size:24px;font-variant-numeric:tabular-nums}
      .adm-card small{color:var(--muted);font-size:12px}
      .adm-dot::before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:8px;background:var(--muted)}
      .adm-dot.good::before{background:var(--good)} .adm-dot.bad::before{background:var(--bad)}
      .adm-dot.warn::before{background:var(--warn)} .adm-dot.info::before{background:var(--info)}
      .adm-panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:18px}
      .adm-panel-head{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px}
      .adm-panel-head span{font-size:13px;color:var(--muted)}
      .adm-muted{color:var(--muted);font-size:13px}
      .adm-ok{color:var(--good);font-size:14px;font-weight:500}
      .adm-badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600}
      .adm-badge.good{background:var(--good-bg);color:var(--good)}
      .adm-badge.warn{background:var(--warn-bg);color:var(--warn)}
      .adm-badge.bad{background:var(--bad-bg);color:var(--bad)}
      .adm-badge.info{background:var(--info-bg);color:var(--info)}
      .adm-progress{height:8px;background:var(--line);border-radius:999px;overflow:hidden;margin-bottom:12px}
      .adm-progress div{height:100%;background:var(--accent);transition:width .4s}
      .adm-current{margin-bottom:8px;font-size:14px}
      .adm-line{display:block;background:#101828;color:#d0d5dd;border-radius:8px;padding:9px 12px;font-size:12px;overflow:auto;white-space:nowrap;margin-bottom:8px}
      .adm-link{background:none;border:0;color:var(--accent);font-size:13px;font-weight:600;padding:0;text-decoration:underline}
      .adm-fail-list{display:flex;flex-direction:column;gap:10px}
      .adm-fail{border:1px solid #fecdca;background:var(--bad-bg);border-radius:10px;padding:12px 14px}
      .adm-fail-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:8px}
      .adm-fail p{font-size:13px;color:#7a271a;margin-bottom:6px;word-break:break-word}
      .adm-fail small{color:#912018;font-size:12px}
      .adm-table-wrap{overflow-x:auto}
      .adm-table{width:100%;border-collapse:collapse;font-size:14px}
      .adm-table th{text-align:left;font-size:12px;color:var(--muted);font-weight:600;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
      .adm-table td{padding:10px;border-bottom:1px solid var(--line);vertical-align:top}
      .adm-table a{color:var(--accent);text-decoration:none}
      .adm-table a:hover{text-decoration:underline}
      .adm-chips{display:flex;flex-wrap:wrap;gap:8px}
      .adm-chip{border:1px solid var(--line);background:#fff;border-radius:999px;padding:6px 12px;font-size:13px;display:inline-flex;gap:8px;align-items:center}
      .adm-chip b{font-variant-numeric:tabular-nums}
      .adm-chip em{color:var(--bad);font-style:normal;font-size:12px}
      .adm-chip.on{background:var(--accent);color:#fff;border-color:var(--accent)}
      .adm-chip.on em{color:#fecdca}
      .adm-more{margin-top:12px;border:1px solid var(--line);background:#fff;border-radius:8px;padding:8px 14px;font-weight:600;font-size:13px}
      .adm-runs{display:flex;flex-direction:column;gap:8px}
      .adm-run{border:1px solid var(--line);border-radius:10px;overflow:hidden}
      .adm-run-head{width:100%;display:grid;grid-template-columns:1.4fr auto auto 1fr auto;gap:12px;align-items:center;padding:11px 14px;background:#fff;border:0;text-align:left;font-size:14px}
      .adm-caret{color:var(--muted)}
      .adm-steps{border-top:1px solid var(--line);background:#fafbfc;padding:6px 14px 10px}
      .adm-step{padding:8px 0;border-bottom:1px dashed var(--line)}
      .adm-step:last-child{border-bottom:0}
      .adm-step-main{display:flex;flex-wrap:wrap;align-items:center;gap:10px;font-size:14px}
      .adm-step-error{color:var(--bad);font-size:13px;margin-top:4px;word-break:break-word}
      .adm-modal{position:fixed;inset:0;background:rgba(16,24,40,.55);display:flex;align-items:center;justify-content:center;padding:20px;z-index:50}
      .adm-modal-card{background:#fff;border-radius:12px;padding:18px;width:min(900px,100%);max-height:85vh;display:flex;flex-direction:column}
      .adm-log{background:#101828;color:#d0d5dd;border-radius:8px;padding:12px;font-size:12px;overflow:auto;margin:10px 0 0;white-space:pre-wrap;word-break:break-word;flex:1}
      @media (max-width:820px){
        .adm-cards{grid-template-columns:repeat(2,minmax(0,1fr))}
        .adm-run-head{grid-template-columns:1fr auto;row-gap:6px}
      }
      @media (max-width:480px){
        .adm-shell{padding:18px 16px 50px}
        .adm-cards{grid-template-columns:1fr}
      }
    `}</style>
  );
}