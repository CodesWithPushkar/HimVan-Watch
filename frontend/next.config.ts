import type { NextConfig } from "next";

const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const apiOrigin = new URL(apiUrl, "http://localhost:3000").origin;

const nextConfig: NextConfig = {
  experimental: {
    agentUpgrade: "security",
  },
  output: process.env.VERCEL ? undefined : "standalone",
  transpilePackages: ["maplibre-gl"],
  poweredByHeader: false,
  images: {
    unoptimized: true,
  },
  async headers() {
    return [
      {
        source: "/vendor/maplibre/:version/:file*",
        headers: [
          { key: "Cache-Control", value: "public, max-age=31536000, immutable" },
        ],
      },
      {
        source: "/(.*)",
        headers: [
          {
            key: "Content-Security-Policy",
            value: `default-src 'self' 'unsafe-inline' 'unsafe-eval' https: http://localhost:* data: blob:; connect-src 'self' ${apiOrigin} http://localhost:* https: data: blob:;`,
          },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "SAMEORIGIN" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
