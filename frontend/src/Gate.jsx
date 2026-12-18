import { useState } from "react";

// Filhal website par username/password. VITE_GATE_HASH set na ho to gate band (sab ko website khuli).
// VITE_GATE_HASH = sha256("username:password")
const GATE_HASH = (import.meta.env.VITE_GATE_HASH || "").trim().toLowerCase();
const STORAGE_KEY = "saleradar_gate";

async function sha256(text) {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function alreadyIn() {
  try {
    return localStorage.getItem(STORAGE_KEY) === GATE_HASH;
  } catch {
    return false;
  }
}

const styles = {
  page: {
    minHeight: "100vh",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    background: "#f5f6fa",
    fontFamily: "Outfit, system-ui, sans-serif",
    padding: 16,
  },
  card: {
    width: "100%",
    maxWidth: 360,
    background: "#fff",
    borderRadius: 16,
    padding: 28,
    boxShadow: "0 8px 30px rgba(0,0,0,0.08)",
  },
  title: { margin: "0 0 4px", fontSize: 26, fontWeight: 700, color: "#111" },
  sub: { margin: "0 0 20px", color: "#666", fontSize: 14 },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "12px 14px",
    marginBottom: 12,
    border: "1px solid #d9dbe3",
    borderRadius: 10,
    fontSize: 16,
    fontFamily: "inherit",
  },
  button: {
    width: "100%",
    padding: "12px 14px",
    border: 0,
    borderRadius: 10,
    background: "#111",
    color: "#fff",
    fontSize: 16,
    fontWeight: 600,
    cursor: "pointer",
  },
  error: { color: "#c62828", fontSize: 14, margin: "0 0 12px" },
};

export default function Gate({ children }) {
  const [open, setOpen] = useState(() => !GATE_HASH || alreadyIn());
  const [user, setUser] = useState("");
  const [pass, setPass] = useState("");
  const [error, setError] = useState("");

  if (open) return children;

  async function submit(event) {
    event.preventDefault();
    if (!globalThis.crypto?.subtle) {
      setError("Is browser mein login nahi chalega (https chahiye).");
      return;
    }
    const hash = await sha256(`${user.trim()}:${pass}`);
    if (hash === GATE_HASH) {
      try {
        localStorage.setItem(STORAGE_KEY, GATE_HASH);
      } catch {
        // storage band ho to bhi is session mein khul jaye
      }
      setOpen(true);
    } else {
      setError("Username ya password ghalat hai.");
    }
  }

  return (
    <div style={styles.page}>
      <form style={styles.card} onSubmit={submit}>
        <h1 style={styles.title}>SaleRadar</h1>
        <p style={styles.sub}>Abhi testing chal rahi hai. Login karein.</p>
        <input
          style={styles.input}
          placeholder="Username"
          autoComplete="username"
          value={user}
          onChange={(e) => setUser(e.target.value)}
        />
        <input
          style={styles.input}
          type="password"
          placeholder="Password"
          autoComplete="current-password"
          value={pass}
          onChange={(e) => setPass(e.target.value)}
        />
        {error && <p style={styles.error}>{error}</p>}
        <button style={styles.button} type="submit">
          Login
        </button>
      </form>
    </div>
  );
}
