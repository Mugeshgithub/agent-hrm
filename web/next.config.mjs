/** @type {import('next').NextConfig} */
const API = process.env.API_URL || "http://127.0.0.1:8000";

const nextConfig = {
  poweredByHeader: false,
  output: "standalone",      // for the Docker image only: `next build` also writes a small server of its own; `next dev` is unchanged
  // the browser only talks to Next; Next forwards /api to the Python server, so the session
  // cookie stays first-party and no CORS setup is needed
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
