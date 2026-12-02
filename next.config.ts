import type { NextConfig } from "next";

const APP_URL = process.env.URL || process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3050";

const nextConfig: NextConfig = {
  env: {
    NEXT_PUBLIC_APP_URL: APP_URL,
  },
  images: { unoptimized: true },
  typescript: { ignoreBuildErrors: true },
  eslint: { ignoreDuringBuilds: true },
  experimental: {
    inlineCss: true,
  },
};

export default nextConfig;
