import path from "node:path";
import type { NextConfig } from "next";

const standalone = process.env.NEXT_STANDALONE === "1";

const nextConfig: NextConfig = {
  output: standalone ? "standalone" : undefined,
  // In a monorepo the standalone server must keep the workspace layout (apps/web/server.js).
  // Pin the tracing root to the repository root so that does not depend on where a lockfile is.
  // `next build` runs from apps/web, two levels below the root.
  outputFileTracingRoot: standalone ? path.resolve(process.cwd(), "../..") : undefined,
  transpilePackages: ["@lfai/case-schema", "@lfai/design-tokens", "@lfai/i18n"],
};

export default nextConfig;
