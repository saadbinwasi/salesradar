import { useEffect, useState } from "react";

/* Mobile: LAAM jaisa category grid (round photos) + deals page ki circle strip.
   Photo har category ke asli product se aati hai (API limit=1), phone mein cache hoti hai. */

const mem = {};
const STORE = "sr_cat_img_v1";

function readStore() {
  try {
    return JSON.parse(sessionStorage.getItem(STORE) || "{}");
  } catch {
    return {};
  }
}
function writeStore() {
  try {
    sessionStorage.setItem(STORE, JSON.stringify(mem));
  } catch {
    /* private mode: koi baat nahi */
  }
}
Object.assign(mem, readStore());

function useImages(api, gender, names) {
  const [, bump] = useState(0);
  useEffect(() => {
    names.forEach((name) => {
      const k = `${gender}|${name}`;
      if (k in mem) return;
      mem[k] = "";
      const cat = name === "All" ? "" : `&category=${encodeURIComponent(name)}`;
      fetch(`${api}/api/sale-products?limit=1&offset=0&sort=discount-desc&gender=${encodeURIComponent(gender)}${cat}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          const p = d && Array.isArray(d.products) ? d.products[0] : null;
          if (p && p.image_url) {
            mem[k] = p.image_url;
            writeStore();
            bump((n) => n + 1);
          }
        })
        .catch(() => {});
    });
  }, [api, gender, names.join("|")]);
  return (name) => mem[`${gender}|${name}`] || "";
}

function Circle({ src, label, small }) {
  return (
    <span className={`cg-c ${small ? "sm" : ""}`}>
      {src ? <img src={src} alt="" loading="lazy" /> : <span className="cg-ph">{String(label).charAt(0)}</span>}
    </span>
  );
}

export function MobileCategories({ tree, api, gender, onSelect, onClose }) {
  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  const [tab, setTab] = useState(() => (genders.find((g) => g.id === gender) ? gender : genders[0] && genders[0].id));
  const active = genders.find((g) => g.id === tab) || genders[0];
  const cats = active && Array.isArray(active.categories) ? active.categories : [];
  const names = ["All", ...cats.map((c) => c.name)];
  const img = useImages(api, active ? active.id : "", names);
  if (!active) return null;

  return (
    <div className="cg" role="dialog" aria-label="Categories">
      <div className="cg-top">
        <button type="button" className="cg-back" aria-label="Close" onClick={onClose}>‹</button>
        <b>Categories</b>
      </div>
      <div className="cg-tabs">
        {genders.map((g) => (
          <button key={g.id} type="button" className={g.id === active.id ? "on" : ""} onClick={() => setTab(g.id)}>
            {g.label}
          </button>
        ))}
      </div>
      <div className="cg-grid">
        <button type="button" className="cg-item" onClick={() => onSelect(active.id, "All", "All")}>
          <Circle src={img("All")} label="All" />
          <span>All {active.label}</span>
        </button>
        {cats.map((c) => (
          <button key={c.name} type="button" className="cg-item" onClick={() => onSelect(active.id, c.name, "All")}>
            <Circle src={img(c.name)} label={c.name} />
            <span>{c.name}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function CategoryStrip({ tree, api, gender, category, onSelect }) {
  const genders = tree && Array.isArray(tree.genders) ? tree.genders.filter((g) => g.count > 0) : [];
  const active = genders.find((g) => g.id === gender) || null;
  const cats = active && Array.isArray(active.categories) ? active.categories : [];
  const img = useImages(api, active ? active.id : "", ["All", ...cats.map((c) => c.name)]);
  if (!active || !cats.length) return null;
  const cur = cats.find(
    (c) => c.name === category || (Array.isArray(c.children) && c.children.some((ch) => ch.as === "category" && ch.name === category)),
  );
  return (
    <div className="cstrip" aria-label="Categories">
      <button type="button" className={`cs-item ${category === "All" ? "on" : ""}`} onClick={() => onSelect(active.id, "All", "All")}>
        <Circle small src={img("All")} label="All" />
        <span>All</span>
      </button>
      {cats.map((c) => (
        <button key={c.name} type="button" className={`cs-item ${cur && cur.name === c.name ? "on" : ""}`} onClick={() => onSelect(active.id, c.name, "All")}>
          <Circle small src={img(c.name)} label={c.name} />
          <span>{c.name}</span>
        </button>
      ))}
    </div>
  );
}

/* Mobile category page (LAAM jaisa): back + title + items, aur Brand/Size/Price dropdown chips. */
export function CatHeader({ title, count, onBack }) {
  return (
    <div className="cath">
      <button type="button" className="cath-back" aria-label="Back to categories" onClick={onBack}>‹</button>
      <div>
        <b>{title}</b>
        <small>{Number(count || 0).toLocaleString()} Items</small>
      </div>
    </div>
  );
}

export function MobileFilterBar({ chips, sheets, onReset }) {
  const [open, setOpen] = useState(null);
  const cur = chips.find((c) => c.key === open);
  const anyOn = chips.some((c) => c.active);
  return (
    <>
      <div className="mfb">
        {chips.map((c) => (
          <button key={c.key} type="button" className={`mfb-chip ${c.active ? "on" : ""}`} onClick={() => setOpen(c.key)}>
            {c.label} <span aria-hidden="true">⌄</span>
          </button>
        ))}
        {anyOn && (
          <button type="button" className="mfb-chip reset" onClick={onReset}>Reset ✕</button>
        )}
      </div>
      {cur && (
        <div className="mfs" role="dialog" aria-label={cur.label}>
          <div className="mfs-bg" onClick={() => setOpen(null)} />
          <div className="mfs-card">
            <div className="mfs-head">
              <b>{cur.label}</b>
              <button type="button" aria-label="Close" onClick={() => setOpen(null)}>✕</button>
            </div>
            <div className="mfs-body">{sheets[cur.key]}</div>
            <button type="button" className="mfs-done" onClick={() => setOpen(null)}>Show results</button>
          </div>
        </div>
      )}
    </>
  );
}
