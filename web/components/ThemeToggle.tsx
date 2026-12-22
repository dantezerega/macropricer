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
// Always sets data-theme (saved choice, else the system setting) so components
// that switch on [data-theme="dark"] follow the system too; follows system
// changes until the reader picks a mode.
export const themeInitScript =
  "(function(){var d=document.documentElement,m=matchMedia('(prefers-color-scheme: dark)'),s=null;" +
  "try{s=localStorage.getItem('theme')}catch(e){}" +
  "function a(){d.dataset.theme=(s==='light'||s==='dark')?s:(m.matches?'dark':'light')}a();" +
  "m.addEventListener('change',function(){try{s=localStorage.getItem('theme')}catch(e){}a()})})()";
