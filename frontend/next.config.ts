import type { NextConfig } from "next";

// Opening a lesson that is not generated yet and grading open answers wait for the AI model.
// The 30-second default of the rewrite proxy cut such requests off with a 500.
const BACKEND_PROXY_TIMEOUT_MS = 120_000;

const config: NextConfig = {
  poweredByHeader: false,
  agentRules: false,
  devIndicators: false,
  experimental: {
    proxyTimeout: BACKEND_PROXY_TIMEOUT_MS,
  },
  async rewrites() {
    const backend = process.env.LEARNING_API_ORIGIN;
    if (!backend) return [];
    return [
      {
        source: "/api/v1/:rest*",
        destination: `${new URL(backend).origin}/api/v1/:rest*`,
      },
    ];
  },
};
export default config;
