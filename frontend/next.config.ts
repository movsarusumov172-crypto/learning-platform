import type { NextConfig } from "next";

const aiAssessmentTimeoutMs = 240_000;

const config: NextConfig = {
  poweredByHeader: false,
  agentRules: false,
  devIndicators: false,
  experimental: {
    // Seven sequential AI assessments can exceed the default 30-second proxy timeout.
    proxyTimeout: aiAssessmentTimeoutMs,
  },
  async headers() {
    // Only public runtime assets are readable by the opaque sandbox iframe.
    return [{
      source: "/python-runtime/:path*",
      headers: [
        { key: "Access-Control-Allow-Origin", value: "*" },
        { key: "Cross-Origin-Resource-Policy", value: "cross-origin" },
      ],
    }];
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
