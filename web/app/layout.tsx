import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { themeInitScript } from "@/components/ThemeToggle";
import "./globals.css";

// Instrument Sans (SIL Open Font License; see /fonts/InstrumentSans-OFL.txt).
const sans = localFont({
  src: "./instrument-sans-latin.woff2",
  weight: "400 700",
  display: "swap",
  variable: "--font-sans",
});

export const metadata: Metadata = {
  title: "macropricer: what markets price for the next FOMC decision",
  description:
    "Kalshi's implied expected move for each upcoming FOMC decision, with outcome probabilities, bid/ask width and history.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1114" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={sans.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body>
        <a href="#main" className="skip">Skip to content</a>
        <SiteHeader />
        <main id="main">{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}
