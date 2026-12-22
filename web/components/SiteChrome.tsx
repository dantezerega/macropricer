import Link from "next/link";
import { ThemeToggle } from "./ThemeToggle";

export const REPO_URL = "https://github.com/dantezerega/macropricer";

export function SiteHeader() {
  return (
    <header className="site-header">
      <Link href="/" className="brand">macropricer</Link>
      <nav aria-label="Main">
        <Link href="/track-record">Track record</Link>
        <Link href="/methodology">Methodology</Link>
      </nav>
      <ThemeToggle />
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <span>Dante Zerega</span>
      <a href={REPO_URL}>GitHub</a>
      <span>Paper trades only</span>
      <span>Not investment advice</span>
      <span className="muted">Market data: Kalshi. Rates: Federal Reserve Bank of New York.</span>
    </footer>
  );
}
