/* Gallery ke helper functions: CDN size, product-images request, hover prefetch. */

/* CDN se sahi size mangna (Shopify: width, Demandware: sw). Baqi URL jaisa hai waisa. */
export function sized(url, width) {
  try {
    const u = new URL(url);
    if (u.hostname.endsWith("cdn.shopify.com")) {
      u.searchParams.set("width", String(width));
      return u.toString();
    }
    if (u.pathname.includes("/dw/image/")) {
      u.search = "";
      u.searchParams.set("sw", String(width));
      return u.toString();
    }
  } catch {
    /* resize nahi ho sakta */
  }
  return url;
}

/* Ek product ki request ek hi baar (hover prefetch + click dono isi ko use karte hain) */
const requests = new Map();
export function loadGallery(apiBase, id) {
  const key = `${apiBase}|${id}`;
  if (!requests.has(key)) {
    if (requests.size > 200) requests.clear();
    const promise = fetch(`${apiBase}/api/product-images/${encodeURIComponent(id)}`)
      .then((res) => (res.ok ? res.json() : null))
      .catch(() => null)
      .then((data) => {
        if (!data) requests.delete(key);
        return data;
      });
    requests.set(key, promise);
  }
  return requests.get(key);
}

let prefetchTimer = 0;
export function schedulePrefetch(apiBase, product) {
  clearTimeout(prefetchTimer);
  if (!product || !(product.id || product.product_url)) return;
  prefetchTimer = setTimeout(() => loadGallery(apiBase, product.id || product.product_url), 250);
}
export function cancelPrefetch() {
  clearTimeout(prefetchTimer);
}
