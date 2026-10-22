import { useState } from "react";

/* Brand chips: ek se zyada brand chun sakte ho.
   value ek string hai: "All" ya "Outfitters,Khaadi" (backend yehi samajhta hai). */

const LIMIT = 6;

export default function BrandChips({ brands, value, onChange, allLabel = "All brands", label = "Filter by brand", limit = LIMIT }) {
  const [showAll, setShowAll] = useState(false);
  const selected = value === "All" ? [] : String(value).split(",").filter(Boolean);
  const visible = showAll ? brands : brands.filter((b, i) => i < limit || selected.includes(b));
  const hidden = brands.length - visible.length;

  function toggle(name) {
    const next = selected.includes(name) ? selected.filter((b) => b !== name) : [...selected, name];
    onChange(next.length ? next.join(",") : "All");
  }

  return (
    <div className="bchips" role="group" aria-label={label}>
      <button
        type="button"
        className={`bchip ${selected.length === 0 ? "on" : ""}`}
        onClick={() => onChange("All")}
      >
        {allLabel}
      </button>
      {visible.map((name) => (
        <button
          key={name}
          type="button"
          aria-pressed={selected.includes(name)}
          className={`bchip ${selected.includes(name) ? "on" : ""}`}
          onClick={() => toggle(name)}
        >
          {name}
        </button>
      ))}
      {hidden > 0 && (
        <button type="button" className="bchip more" onClick={() => setShowAll(true)}>
          + {hidden} more
        </button>
      )}
      {showAll && brands.length > limit && (
        <button type="button" className="bchip more" onClick={() => setShowAll(false)}>
          Show less
        </button>
      )}
    </div>
  );
}
