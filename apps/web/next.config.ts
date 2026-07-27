import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Standalone output is what apps/web/Dockerfile copies into the runtime
  // image - a self-contained server.js + pruned node_modules, no need to
  // ship the whole monorepo or run `pnpm install` in the final image.
  output: "standalone",
};

export default nextConfig;
