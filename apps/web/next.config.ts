import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: process.env.NEXT_STANDALONE === "1" ? "standalone" : undefined,
  transpilePackages: ["@lfai/case-schema", "@lfai/design-tokens", "@lfai/i18n"],
};

export default nextConfig;
