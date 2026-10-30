import "./WishlistLoader.css";

/**
 * Salesman wishlist loaders.
 *
 *   <WishlistLoader />                 big loader while the wishlist loads
 *   <WishlistLoaderMini />             tiny bag for inside a button
 */

const HEART = "M0 9 C-16 -2 -11 -17 0 -8 C11 -17 16 -2 0 9 Z";

function BagArt() {
  return (
    <>
      <ellipse className="wl-shadow" cx="80" cy="146" rx="50" ry="6" fill="#2A1B5C" opacity=".12" />
      <g stroke="#2A1B5C" strokeWidth="4" strokeLinejoin="round" strokeLinecap="round">
        {/* back handle */}
        <path d="M62 66 q0 -24 18 -24 q18 0 18 24" fill="none" strokeWidth="5" />

        {/* hearts falling into the bag (drawn behind the bag front) */}
        <g transform="translate(80 40)">
          <g className="wl-heart wl-h1 h-l"><path d={HEART} fill="#FF6B3D" /></g>
          <g className="wl-heart wl-h2 h-c"><path d={HEART} fill="#C8F04A" /></g>
          <g className="wl-heart wl-h3 h-r"><path d={HEART} fill="#FF6B3D" /></g>
        </g>

        {/* bag */}
        <g className="wl-bag">
          <path d="M38 68 h84 l6 72 h-96 z" fill="#FFFFFF" />
          <path d="M38 68 h84 l1.2 13 h-86.4 z" fill="#ECE6FF" />
          <circle cx="62" cy="75" r="2.5" fill="#2A1B5C" stroke="none" />
          <circle cx="98" cy="75" r="2.5" fill="#2A1B5C" stroke="none" />
          <g className="wl-badge">
            <path d="M80 122 C60 108 66 90 80 101 C94 90 100 108 80 122 Z" fill="#FF6B3D" />
            <path d="M70 100 q3 -4 7 -1" stroke="#fff" strokeWidth="3" fill="none" opacity=".8" />
          </g>
        </g>
      </g>

      {/* sparkles at the bag mouth */}
      <path className="wl-spark" d="M42 52 l2 5 l5 2 l-5 2 l-2 5 l-2 -5 l-5 -2 l5 -2 z" fill="#FF6B3D" />
      <path
        className="wl-spark wl-s2"
        d="M118 48 l1.8 4.2 l4.2 1.8 l-4.2 1.8 l-1.8 4.2 l-1.8 -4.2 l-4.2 -1.8 l4.2 -1.8 z"
        fill="#C8F04A"
        stroke="#2A1B5C"
        strokeWidth="1.2"
      />
    </>
  );
}

export default function WishlistLoader({ text = <><b>Packing</b> your wishlist…</> }) {
  return (
    <div className="wl" role="status" aria-live="polite">
      <svg className="wl-svg" viewBox="0 0 160 160" aria-hidden="true">
        <BagArt />
      </svg>
      <p>{text}</p>
    </div>
  );
}

export function WishlistLoaderMini({ size = 30 }) {
  return (
    <svg
      className="wl-svg wl-mini"
      style={{ width: size, height: size }}
      viewBox="0 0 160 160"
      aria-hidden="true"
    >
      <BagArt />
    </svg>
  );
}