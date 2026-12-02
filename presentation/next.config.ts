import type { NextConfig } from "next";

// Static export: the built `out/` folder works offline and serves as the backup copy.
const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  poweredByHeader: false,
  devIndicators: false,
};

export default config;
