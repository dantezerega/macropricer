import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Lets two local dev servers (real data and the synthetic preview) run side by side.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default config;
