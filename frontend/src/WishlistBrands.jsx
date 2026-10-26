import { useState } from "react";

function isShopifyUrl(url) {
  const value = String(url || "");
  return value.includes("/products/") && !/\.html(\?|$)/i.test(value);
}

function money(value) {
  return "Rs. " + Math.round(value).toLocaleString("en-US");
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
      return {
        name,
        items,
        total,
        save: Math.max(0, was - total),
        shopify: items.every((p) => isShopifyUrl(p.product_url)),
      };
    })
    .sort((a, b) => b.save - a.save);
}

function CartBar({ group, apiBase }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  async function openCart() {
    if (busy) return;
    setBusy(true);
    setNote("");
    const tab = window.open("", "_blank");
    try {
      const params = new URLSearchParams();
      group.items.forEach((p) => params.append("u", p.product_url));
      const res = await fetch(`${apiBase}/api/cart-link?${params.toString()}`);
      if (!res.ok) throw new Error("cart-link failed");
      const data = await res.json();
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

  function openAll() {
    setNote("");
    let blocked = false;
    group.items.forEach((p) => {
      const w = window.open(p.product_url, "_blank");
      if (w) w.opener = null;
      else blocked = true;
    });
    if (blocked) {
      setNote("Browser ne kuch tabs roke. Pop-ups allow karo ya Copy all links use karo.");
    }
  }

  async function copyLinks() {
    const text = group.items.map((p) => p.product_url).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setNote("Links copy ho gaye.");
    } catch (error) {
      setNote("Copy nahi ho saka. Links ek ek karke kholo.");
    }
  }

  return (
    <div className="wl-bar">
      <div className="wl-totals">
        <span className="wl-total-label">Total</span>
        <strong className="wl-total">{money(group.total)}</strong>
      </div>
      {group.save > 0 && <span className="wl-save">You save {money(group.save)}</span>}
      {group.shopify ? (
        <button type="button" className="wl-cart-btn" onClick={openCart} disabled={busy}>
          {busy ? "Opening…" : `Open cart · ${group.items.length} items`}
        </button>
      ) : (
        <div className="wl-links">
          <p className="wl-note">Is brand ka shared cart nahi ban sakta. Products brand ki site par khulenge, wahan se cart mein daalo:</p>
          <div className="wl-rows">
            {group.items.map((p) => (
              <a
                key={p.product_url}
                className="wl-row"
                href={p.product_url}
                target="_blank"
                rel="noopener noreferrer"
              >
                {p.image_url && <img className="wl-row-img" src={p.image_url} alt="" loading="lazy" />}
                <span className="wl-row-title">{p.title}</span>
                <span className="wl-row-price">{money(Number(p.price) || 0)}</span>
                <span className="wl-row-go" aria-hidden="true">↗</span>
              </a>
            ))}
          </div>
          <div className="wl-link-actions">
            <button type="button" className="wl-cart-btn wl-cart-btn-wide" onClick={openAll}>
              Open all {group.items.length} products
            </button>
            <button type="button" className="wl-outline-btn" onClick={copyLinks}>
              Copy all links
            </button>
          </div>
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
          {group.items.length > 1 && group.shopify && <CartBar group={group} apiBase={apiBase} />}
        </section>
      ))}
    </div>
  );
}
