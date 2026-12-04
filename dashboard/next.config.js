/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "standalone",
  async rewrites() {
    return [
      {
        source: "/api/agent/:path*",
        destination: `${process.env.AGENT_SERVICE_URL || "http://agent-service:8000"}/:path*`,
      },
      // NOTE: /api/gw/* is intentionally NOT rewritten here.
      // The route handler at src/app/api/gw/[...path]/route.ts proxies these
      // requests and injects the Bearer token from GATEWAY_API_KEY. If we
      // re-add a rewrite for the same path, Next.js bypasses the handler.
    ];
  },
};

module.exports = nextConfig;
