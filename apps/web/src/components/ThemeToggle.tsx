"use client";

import { useEffect, useState } from "react";

type Props = {
  label: string;
  lightLabel: string;
  darkLabel: string;
  initialTheme?: "light" | "dark"; // effective value from server (override ?? agency default)
  onPersist?: (theme: "light" | "dark") => void;
};

export function ThemeToggle({ label, lightLabel, darkLabel, initialTheme, onPersist }: Props) {
  const [theme, setTheme] = useState<"light" | "dark" | null>(null);

  useEffect(() => {
    let saved: string | null = null;
    try {
      saved = localStorage.getItem("theme");
    } catch {
      /* ignore */
    }
    if (saved !== "light" && saved !== "dark" && initialTheme) {
      document.documentElement.setAttribute("data-theme", initialTheme);
      try {
        localStorage.setItem("theme", initialTheme);
      } catch {
        /* ignore */
      }
      setTheme(initialTheme);
      return;
    }
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "light" ? "light" : "dark");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggle() {
    const next = theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    const meta = document.querySelector('meta[name="theme-color"]');
    meta?.setAttribute("content", next === "light" ? "#F5F3EF" : "#0F0E0C");
    try {
      localStorage.setItem("theme", next);
    } catch {
      /* storage may be unavailable; the choice just won't persist */
    }
    setTheme(next);
    onPersist?.(next);
  }

  return (
    <button type="button" className="btn" onClick={toggle} aria-label={label}>
      {theme === "light" ? darkLabel : lightLabel}
    </button>
  );
}