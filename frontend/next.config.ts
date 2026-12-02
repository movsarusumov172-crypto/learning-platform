import type { NextConfig } from "next";

const config: NextConfig = {
  poweredByHeader: false,
  agentRules: false,
  devIndicators: false,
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
  async headers() {
    // Lesson widgets are srcdoc iframes, which this policy does not affect. It stops a widget
    // from navigating its frame to any URL, where the widget's own CSP would no longer apply.
    return [
      {
        source: "/:path*",
        headers: [{ key: "Content-Security-Policy", value: "frame-src 'none'" }],
      },
    ];
  },
};
export default config;
