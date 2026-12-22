"use client";
import { useEffect, useState } from "react";

type Theme = "light" | "dark";

/** Follows the system setting until the reader picks one; the choice is kept. */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme | null>(null);
  useEffect(() => {
    const t = document.documentElement.dataset.theme as Theme | undefined;
    setTheme(t ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  }, []);
  if (!theme) return <span className="theme-toggle" aria-hidden="true" />;
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      className="theme-toggle"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        try { localStorage.setItem("theme", next); } catch {}
        setTheme(next);
      }}
    >
      <span aria-hidden="true">{next === "dark" ? "Dark" : "Light"}</span>
      <span className="sr-only">{next === "dark" ? "Switch to dark mode" : "Switch to light mode"}</span>
    </button>
  );
}

/** Runs before paint so a saved choice does not flash. */
export const themeInitScript =
  "try{var t=localStorage.getItem('theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}";
