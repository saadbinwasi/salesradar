import { useState } from "react";

const SAPPHIRE_SIZES = ["XS", "S", "M", "L", "XL"];

function isShopifyUrl(url) {
  const value = String(url || "");
  return value.includes("/products/") && !/\.html(\?|$)/i.test(value);
}

function isSapphireUrl(url) {
  try {
    const parsed = new URL(url);
    return /(^|\.)sapphireonline\.pk$/i.test(parsed.hostname) && /\.html$/i.test(parsed.pathname);
  } catch (error) {
    return false;
  }
}

function needsSize(url) {
  return /_999\.html(\?|$)/i.test(String(url || ""));
}

function usableSizes(product) {
  return (product.sizes || [])
    .filter((s) => s && s.available && SAPPHIRE_SIZES.includes(String(s.size).toUpperCase()))
    .map((s) => String(s.size).toUpperCase());
}

function defaultSize(product) {
  const list = usableSizes(product);
  return list.includes("M") ? "M" : list[0] || "";
}

function money(value) {
  return "Rs. " + Math.round(value).toLocaleString("en-US");
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function groupByBrand(products) {
  const map = new Map();
  products.forEach((product) => {
    const name = product.brand || "Other";
    if (!map.has(name)) map.set(name, []);
    map.get(name).push(product);
  });
  return [...map.entries()]
    .map(([name, items]) => {
      const total = items.reduce((sum, p) => sum + (Number(p.price) || 0), 0);
      const was = items.reduce(
        (sum, p) => sum + (Number(p.original_price) || Number(p.price) || 0),
        0
      );
      let kind = "links";
      if (items.every((p) => isShopifyUrl(p.product_url))) kind = "shopify";
      else if (items.every((p) => isSapphireUrl(p.product_url))) kind = "sapphire";
      return { name, items, total, save: Math.max(0, was - total), kind };
    })
    .sort((a, b) => b.save - a.save);
}

function CartBar({ group, apiBase }) {
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [note, setNote] = useState("");
  const [sizes, setSizes] = useState({});
  const sizeOf = (p) => sizes[p.product_url] ?? defaultSize(p);

  async function requestCart() {
    const params = new URLSearchParams();
    group.items.forEach((p) => {
      params.append("u", p.product_url);
      params.append("s", group.kind === "sapphire" ? sizeOf(p) : "");
    });
    const res = await fetch(`${apiBase}/api/cart-link?${params.toString()}`);
    if (!res.ok) throw new Error("cart-link failed");
    return res.json();
  }

  async function openShopifyCart() {
    if (busy) return;
    setBusy(true);
    setNote("");
    const tab = window.open("", "_blank");
    try {
      const data = await requestCart();
      if (!data.cart_url) {
        if (tab) tab.close();
        setNote("Sab items sold out hain, cart nahi ban saka.");
        return;
      }
      if (tab) tab.location.href = data.cart_url;
      else window.location.href = data.cart_url;
      const skipped = (data.skipped || []).length;
      if (skipped > 0) {
        setNote(`${data.added} items cart mein gaye, ${skipped} sold out ya available nahi the.`);
      }
    } catch (error) {
      if (tab) tab.close();
      setNote("Cart nahi ban saka. Dobara koshish karo.");
    } finally {
      setBusy(false);
    }
  }

  async function addSapphireItems() {
    if (busy) return;
    const tab = window.open("", "_blank");
    if (!tab) {
      setNote("Pop-up block hai. Browser mein pop-ups allow karo aur dobara dabao.");
      return;
    }
    setBusy(true);
    setNote("");
    try {
      const data = await requestCart();
      const steps = data.steps || [];
      if (steps.length === 0) {
        tab.close();
        setNote("Cart nahi ban saka (size ya stock ka masla).");
        return;
      }
      let done = 0;
      for (let i = 0; i < steps.length; i += 1) {
        if (tab.closed) break;
        setProgress(`Adding ${i + 1}/${steps.length}…`);
        tab.location.href = steps[i];
        await sleep(2200);
        done += 1;
      }
      if (!tab.closed) tab.location.href = data.final_url;
      const skipped = (data.skipped || []).length;
      if (done < steps.length) {
        setNote(`Tab band ho gaya, sirf ${done} items add hue.`);
      } else if (skipped > 0) {
        setNote(`${steps.length} items add hue, ${skipped} ka size ya stock nahi mila.`);
      }
    } catch (error) {
      tab.close();
      setNote("Cart nahi ban saka. Dobara koshish karo.");
    } finally {
      setBusy(false);
      setProgress("");
    }
  }

  return (
    <div className="wl-bar">
      <div className="wl-totals">
        <span className="wl-total-label">Total</span>
        <strong className="wl-total">{money(group.total)}</strong>
      </div>
      {group.save > 0 && <span className="wl-save">You save {money(group.save)}</span>}

      {group.kind === "shopify" && (
        <button type="button" className="wl-cart-btn" onClick={openShopifyCart} disabled={busy}>
          {busy ? "Opening…" : `Open cart · ${group.items.length} items`}
        </button>
      )}

      {group.kind === "sapphire" && (
        <>
          <div className="wl-rows">
            {group.items.map((p) => {
              const list = usableSizes(p);
              return (
                <div className="wl-row" key={p.product_url}>
                  {p.image_url && <img className="wl-row-img" src={p.image_url} alt="" loading="lazy" />}
                  <span className="wl-row-title">{p.title}</span>
                  {needsSize(p.product_url) ? (
                    list.length > 0 ? (
                      <select
                        className="wl-select"
                        aria-label={`Size for ${p.title}`}
                        value={sizeOf(p)}
                        onChange={(event) =>
                          setSizes((current) => ({ ...current, [p.product_url]: event.target.value }))
                        }
                      >
                        {list.map((size) => (
                          <option key={size} value={size}>
                            {size}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="wl-row-note">Size nahi mila</span>
                    )
                  ) : (
                    <span className="wl-row-note">Unstitched</span>
                  )}
                </div>
              );
            })}
          </div>
          <button type="button" className="wl-cart-btn" onClick={addSapphireItems} disabled={busy}>
            {busy ? progress || "Opening…" : `Add all ${group.items.length} to ${group.name} cart`}
          </button>
        </>
      )}

      {group.kind === "links" && (
        <div className="wl-links">
          <p className="wl-note">Is brand ka ek cart link nahi ban sakta. Har product brand ki site par kholo:</p>
          {group.items.map((p, i) => (
            <a
              key={p.product_url}
              className="wl-link"
              href={p.product_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              {i + 1}. {p.title} ↗
            </a>
          ))}
        </div>
      )}

      {note && (
        <p className="wl-note" role="status">
          {note}
        </p>
      )}
      <p className="wl-disclaimer">
        Please check the price before ordering. Delivery charges are set by the brand and added at checkout.
      </p>
    </div>
  );
}

export default function WishlistBrands({ products, apiBase, renderCard }) {
  const groups = groupByBrand(products);
  return (
    <div className="wl-brands">
      {groups.map((group) => (
        <section className="wl-section" key={group.name} aria-label={`${group.name} wishlist`}>
          <div className="wl-head">
            <h2>{group.name}</h2>
            <span className="wl-count">
              {group.items.length} {group.items.length === 1 ? "item" : "items"}
            </span>
          </div>
          <div className="product-grid">
            {group.items.map((product, index) => renderCard(product, index))}
          </div>
          {group.items.length > 1 && <CartBar group={group} apiBase={apiBase} />}
        </section>
      ))}
    </div>
  );
}
