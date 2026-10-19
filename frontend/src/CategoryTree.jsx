import { useCallback, useEffect, useMemo, useRef, useState } from "react";

/* Admin "Category Tree": brand -> scraper category -> website category.
   Live data /api/admin/category-tree se. Nodes drag ho sakte hain. */

const COL_X = { brand: 20, raw: 310, display: 640 };
const NODE_W = { brand: 200, raw: 230, display: 230 };
const ROW = { brand: 52, raw: 34, display: 42 };
const GAP = 14;

const STATE_COLOR = {
  ok: { fill: "#e8f7ee", stroke: "#4cb782", line: "#4cb782" },
  new: { fill: "#fff4d6", stroke: "#e0a526", line: "#e0a526" },
  bad: { fill: "#fde8e8", stroke: "#e06060", line: "#e06060" },
};

function fmt(n) {
  return Number(n || 0).toLocaleString();
}

function curve(x1, y1, x2, y2) {
  const mid = (x1 + x2) / 2;
  return `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`;
}

function buildLayout(tree, expanded) {
  const nodes = {};
  const edges = [];
  let cursor = 0;

  tree.brands.forEach((brand) => {
    const bId = `b:${brand.brand}`;
    const isOpen = expanded.has(brand.brand);
    const groupH = isOpen ? brand.cats.length * ROW.raw : 0;
    const blockH = Math.max(groupH, ROW.brand);

    nodes[bId] = {
      id: bId, kind: "brand", label: brand.brand, count: brand.total,
      x: COL_X.brand, y: cursor + (blockH - ROW.brand) / 2,
      w: NODE_W.brand, h: ROW.brand - 8, data: brand, open: isOpen,
    };

    if (isOpen) {
      brand.cats.forEach((cat, i) => {
        const rId = `r:${brand.brand}|${cat.raw}`;
        nodes[rId] = {
          id: rId, kind: "raw", label: cat.raw, count: cat.count,
          x: COL_X.raw, y: cursor + i * ROW.raw,
          w: NODE_W.raw, h: ROW.raw - 6, data: cat, brand: brand.brand,
        };
        edges.push({ from: bId, to: rId, count: cat.count, state: "ok" });
        cat.targets.forEach((target) => {
          edges.push({
            from: rId, to: `d:${target.display}`, count: target.count,
            state: target.state, brand: brand.brand,
          });
        });
      });
    }
    cursor += blockH + GAP;
  });

  tree.displays.forEach((disp, i) => {
    const dId = `d:${disp.name}`;
    nodes[dId] = {
      id: dId, kind: "display", label: disp.name, count: disp.count,
      x: COL_X.display, y: i * ROW.display, w: NODE_W.display,
      h: ROW.display - 8, data: disp, state: disp.state,
    };
  });

  const height = Math.max(cursor, tree.displays.length * ROW.display) + 20;
  return { nodes, edges, height };
}

export default function CategoryTree({ apiBase, headers }) {
  const [open, setOpen] = useState(false);
  const [tree, setTree] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(() => new Set());
  const [selected, setSelected] = useState(null);
  const [hover, setHover] = useState(null);
  const [search, setSearch] = useState("");
  const [zoom, setZoom] = useState(1);
  const [offsets, setOffsets] = useState({});
  const dragRef = useRef(null);
  const movedRef = useRef(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${apiBase}/api/admin/category-tree`, { headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setTree(data);
      setExpanded((prev) =>
        prev.size || !data.brands.length ? prev : new Set([data.brands[0].brand]),
      );
    } catch (err) {
      setError(String(err.message || err));
    } finally {
      setLoading(false);
    }
  }, [apiBase, headers]);

  useEffect(() => {
    if (open && !tree && !loading && !error) load();
  }, [open, tree, loading, error, load]);

  const layout = useMemo(
    () => (tree ? buildLayout(tree, expanded) : null),
    [tree, expanded],
  );

  const pos = (node) => {
    const o = offsets[node.id] || { dx: 0, dy: 0 };
    return { x: node.x + o.dx, y: node.y + o.dy };
  };

  const query = search.trim().toLowerCase();
  const matches = (node) => !query || node.label.toLowerCase().includes(query);

  const focusId = hover || (selected && selected.id) || null;
  const connected = useMemo(() => {
    if (!layout || !focusId) return null;
    const ids = new Set([focusId]);
    // peeche (brand taraf) aur aage (website category taraf) alag alag chalo
    [["from", "to"], ["to", "from"]].forEach(([a, b]) => {
      const queue = [focusId];
      const seen = new Set([focusId]);
      while (queue.length) {
        const cur = queue.shift();
        layout.edges.forEach((e) => {
          if (e[a] === cur && !seen.has(e[b])) {
            seen.add(e[b]);
            ids.add(e[b]);
            queue.push(e[b]);
          }
        });
      }
    });
    return ids;
  }, [layout, focusId]);

  function onPointerDown(event, node) {
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    const o = offsets[node.id] || { dx: 0, dy: 0 };
    dragRef.current = {
      id: node.id, sx: event.clientX, sy: event.clientY, ox: o.dx, oy: o.dy,
    };
    movedRef.current = false;
  }

  function onPointerMove(event) {
    const d = dragRef.current;
    if (!d) return;
    const dx = (event.clientX - d.sx) / zoom;
    const dy = (event.clientY - d.sy) / zoom;
    if (Math.abs(dx) + Math.abs(dy) > 3) movedRef.current = true;
    setOffsets((prev) => ({ ...prev, [d.id]: { dx: d.ox + dx, dy: d.oy + dy } }));
  }

  function onPointerUp(node) {
    dragRef.current = null;
    if (!movedRef.current) clickNode(node);
  }

  function clickNode(node) {
    setSelected(node);
    if (node.kind === "brand") {
      setExpanded((prev) => {
        const next = new Set(prev);
        if (next.has(node.label)) next.delete(node.label);
        else next.add(node.label);
        return next;
      });
    }
  }

  const attention = tree ? tree.attention : { new: 0, bad: 0 };

  return (
    <section className="ct-wrap">
      <style>{CSS}</style>
      <button type="button" className="ct-toggle" onClick={() => setOpen((v) => !v)}>
        <span>{open ? "▾" : "▸"} Category Tree</span>
        <small>brand → scraper category → website category</small>
        {tree && (attention.new > 0 || attention.bad > 0) && (
          <span className="ct-alert">
            {attention.new > 0 && `${attention.new} nayi`}
            {attention.new > 0 && attention.bad > 0 && " · "}
            {attention.bad > 0 && `${attention.bad} galat`}
          </span>
        )}
      </button>

      {open && (
        <div className="ct-body">
          <div className="ct-bar">
            <input
              className="ct-search"
              placeholder="Search brand or category..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button type="button" onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.1).toFixed(2)))}>+</button>
            <button type="button" onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.1).toFixed(2)))}>−</button>
            <button type="button" onClick={() => { setZoom(1); setOffsets({}); }}>Fit view</button>
            <button type="button" onClick={() => tree && setExpanded(new Set(tree.brands.map((b) => b.brand)))}>Sab kholo</button>
            <button type="button" onClick={() => setExpanded(new Set())}>Sab band</button>
            <button type="button" onClick={load} disabled={loading}>{loading ? "..." : "Refresh"}</button>
          </div>

          {error && <p className="ct-error">Tree load nahi hua: {error}</p>}
          {!tree && loading && <p className="ct-muted">Live data aa raha hai...</p>}

          {tree && layout && (
            <div className="ct-main">
              <div className="ct-canvas">
                <div className="ct-heads">
                  <span style={{ left: COL_X.brand * zoom }}>1. BRAND</span>
                  <span style={{ left: COL_X.raw * zoom }}>2. SCRAPER CATEGORY</span>
                  <span style={{ left: COL_X.display * zoom }}>3. WEBSITE CATEGORY</span>
                </div>
                <svg
                  width={(COL_X.display + NODE_W.display + 30) * zoom}
                  height={layout.height * zoom}
                  viewBox={`0 0 ${COL_X.display + NODE_W.display + 30} ${layout.height}`}
                  onPointerMove={onPointerMove}
                >
                  {layout.edges.map((e, i) => {
                    const a = layout.nodes[e.from];
                    const b = layout.nodes[e.to];
                    if (!a || !b) return null;
                    const pa = pos(a);
                    const pb = pos(b);
                    const on = !connected || (connected.has(e.from) && connected.has(e.to));
                    return (
                      <path
                        key={i}
                        d={curve(pa.x + a.w, pa.y + a.h / 2, pb.x, pb.y + b.h / 2)}
                        fill="none"
                        stroke={STATE_COLOR[e.state]?.line || "#9aa7b4"}
                        strokeWidth={Math.max(1, Math.min(7, Math.sqrt(e.count) / 3))}
                        strokeDasharray={e.state === "bad" ? "5 4" : undefined}
                        opacity={on ? 0.75 : 0.1}
                      />
                    );
                  })}
                  {Object.values(layout.nodes).map((node) => {
                    const p = pos(node);
                    const color =
                      node.kind === "display"
                        ? STATE_COLOR[node.state]
                        : node.kind === "brand"
                        ? { fill: "#eaf1ff", stroke: "#5b8def" }
                        : { fill: "#f3f5f8", stroke: "#b8c1cc" };
                    const dim = (connected && !connected.has(node.id)) || !matches(node);
                    const isSel = selected && selected.id === node.id;
                    return (
                      <g
                        key={node.id}
                        transform={`translate(${p.x},${p.y})`}
                        opacity={dim ? 0.25 : 1}
                        style={{ cursor: "grab" }}
                        onPointerDown={(e) => onPointerDown(e, node)}
                        onPointerUp={() => onPointerUp(node)}
                        onPointerEnter={() => setHover(node.id)}
                        onPointerLeave={() => setHover(null)}
                      >
                        <rect
                          width={node.w} height={node.h} rx="9"
                          fill={color.fill} stroke={isSel ? "#1b6ec2" : color.stroke}
                          strokeWidth={isSel ? 2.5 : 1.2}
                        />
                        <text x="12" y={node.h / 2 + 4.5} fontSize="13" fontWeight={node.kind === "raw" ? 500 : 600} fill="#1d2733">
                          {(node.kind === "brand" ? (node.open ? "▾ " : "▸ ") : "") +
                            (node.label.length > 24 ? node.label.slice(0, 23) + "…" : node.label)}
                        </text>
                        <text x={node.w - 12} y={node.h / 2 + 4.5} fontSize="12" textAnchor="end" fill="#52606d">
                          {fmt(node.count)}
                        </text>
                        {node.kind === "display" && node.state === "new" && (
                          <text x={node.w - 52} y={node.h / 2 + 4} fontSize="9.5" textAnchor="end" fill="#a06b00" fontWeight="700">NEW</text>
                        )}
                        {node.kind === "display" && node.state === "bad" && (
                          <text x={node.w - 52} y={node.h / 2 + 4} fontSize="9.5" textAnchor="end" fill="#b02a2a" fontWeight="700">CHECK</text>
                        )}
                      </g>
                    );
                  })}
                </svg>
              </div>

              <aside className="ct-side">
                <Details node={selected} tree={tree} />
              </aside>
            </div>
          )}

          <p className="ct-legend">
            <i style={{ background: "#4cb782" }} /> theek &nbsp;
            <i style={{ background: "#e0a526" }} /> nayi category (faisla chahiye) &nbsp;
            <i style={{ background: "#e06060" }} /> Other / galat bucket &nbsp;·&nbsp;
            Brand par click = kholo/band, nodes ko drag karein.
          </p>
        </div>
      )}
    </section>
  );
}

function Samples({ items }) {
  if (!items || !items.length) return null;
  return (
    <div className="ct-samples">
      {items.map((s, i) => (
        <a key={i} href={s.product_url || "#"} target="_blank" rel="noreferrer" className="ct-sample">
          {s.image_url ? (
            <img src={s.image_url} alt="" loading="lazy" onError={(e) => { e.currentTarget.style.display = "none"; }} />
          ) : (
            <span className="ct-noimg" />
          )}
          <span>
            <b>{s.title}</b>
            <small>{s.gender || ""}{s.price ? ` · PKR ${fmt(s.price)}` : ""}</small>
          </span>
        </a>
      ))}
    </div>
  );
}

function Details({ node, tree }) {
  if (!node) {
    return <p className="ct-muted">Kisi node par click karein: ginti aur sample products yahan aayenge.</p>;
  }

  if (node.kind === "brand") {
    return (
      <>
        <h4>{node.label}</h4>
        <p className="ct-muted">{fmt(node.count)} products · {node.data.cats.length} scraper categories</p>
        <ul className="ct-list">
          {node.data.cats.map((c) => (
            <li key={c.raw}>
              <b>{c.raw}</b> ({fmt(c.count)}) →{" "}
              {c.targets.map((t) => `${t.display} ${fmt(t.count)}`).join(", ")}
            </li>
          ))}
        </ul>
      </>
    );
  }

  if (node.kind === "raw") {
    return (
      <>
        <h4>{node.brand} / {node.label}</h4>
        <p className="ct-muted">{fmt(node.count)} products is category se aaye</p>
        {node.data.targets.map((t) => (
          <div key={t.display} className="ct-target">
            <p><b>{t.display}</b> — {fmt(t.count)} <em className={`ct-pill ${t.state}`}>{t.state === "ok" ? "theek" : t.state === "new" ? "nayi" : "check"}</em></p>
            <Samples items={t.samples} />
          </div>
        ))}
      </>
    );
  }

  const sources = [];
  tree.brands.forEach((b) =>
    b.cats.forEach((c) =>
      c.targets.forEach((t) => {
        if (t.display === node.label) sources.push({ brand: b.brand, raw: c.raw, count: t.count, samples: t.samples });
      }),
    ),
  );
  sources.sort((a, b) => b.count - a.count);

  return (
    <>
      <h4>{node.label}</h4>
      <p className="ct-muted">{fmt(node.count)} products website par is category mein dikh rahe hain</p>
      {sources.slice(0, 12).map((s) => (
        <div key={s.brand + s.raw} className="ct-target">
          <p><b>{s.brand}</b> / {s.raw} — {fmt(s.count)}</p>
          <Samples items={s.samples.slice(0, 2)} />
        </div>
      ))}
    </>
  );
}

const CSS = `
.ct-wrap{margin:0 0 20px;border:1px solid var(--line,#e3e8ee);border-radius:14px;background:var(--card,#fff);overflow:hidden}
.ct-toggle{width:100%;display:flex;gap:12px;align-items:center;padding:14px 16px;border:0;background:transparent;font:inherit;font-weight:700;cursor:pointer;text-align:left;color:inherit}
.ct-toggle small{font-weight:400;color:var(--muted,#667);flex:1}
.ct-alert{background:#fff4d6;color:#8a5a00;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700}
.ct-body{padding:0 16px 16px}
.ct-bar{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.ct-bar button{border:1px solid var(--line,#d5dbe3);background:transparent;border-radius:8px;padding:6px 10px;cursor:pointer;font:inherit;color:inherit}
.ct-search{flex:1;min-width:180px;border:1px solid var(--line,#d5dbe3);border-radius:8px;padding:7px 10px;font:inherit;background:transparent;color:inherit}
.ct-main{display:flex;gap:14px;align-items:flex-start}
.ct-canvas{flex:1;min-width:0;overflow:auto;max-height:72vh;border:1px dashed var(--line,#d5dbe3);border-radius:10px;padding:8px;position:relative;touch-action:none;background-image:radial-gradient(#d8dee6 1px,transparent 1px);background-size:18px 18px}
.ct-heads{position:relative;height:22px;font-size:11px;font-weight:700;letter-spacing:.04em;color:var(--muted,#667)}
.ct-heads span{position:absolute;top:0}
.ct-side{width:300px;flex:none;max-height:72vh;overflow:auto;border:1px solid var(--line,#e3e8ee);border-radius:10px;padding:12px;font-size:13px}
.ct-side h4{margin:0 0 4px}
.ct-muted{color:var(--muted,#667);font-size:13px;margin:4px 0 8px}
.ct-error{color:#b02a2a}
.ct-list{padding-left:16px;margin:6px 0;font-size:12.5px}
.ct-target{border-top:1px solid var(--line,#e3e8ee);padding-top:8px;margin-top:8px}
.ct-target p{margin:0 0 6px}
.ct-pill{font-style:normal;font-size:11px;border-radius:999px;padding:1px 8px;margin-left:4px}
.ct-pill.ok{background:#e8f7ee;color:#1d7a4a}.ct-pill.new{background:#fff4d6;color:#8a5a00}.ct-pill.bad{background:#fde8e8;color:#b02a2a}
.ct-samples{display:flex;flex-direction:column;gap:6px}
.ct-sample{display:flex;gap:8px;align-items:center;text-decoration:none;color:inherit}
.ct-sample img,.ct-noimg{width:42px;height:52px;object-fit:cover;border-radius:6px;background:#eef1f5;flex:none}
.ct-sample span{display:flex;flex-direction:column;min-width:0}
.ct-sample b{font-weight:600;font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ct-sample small{color:var(--muted,#667)}
.ct-legend{font-size:12px;color:var(--muted,#667);margin:10px 0 0}
.ct-legend i{display:inline-block;width:10px;height:10px;border-radius:3px;vertical-align:middle;margin-right:4px}
@media (max-width:900px){.ct-main{flex-direction:column}.ct-side{width:auto}}
`;
