// The name of the API service in docker-compose.yml. Set API_URL to run the dashboard without Docker.
const API_URL = process.env.API_URL || 'http://api:8000';

/** @type {import('next').NextConfig} */
module.exports = {
  reactStrictMode: true,
  typescript: { ignoreBuildErrors: true },
  eslint: { ignoreDuringBuilds: true },
  rewrites: async () => [
    { source: '/api/:path*', destination: `${API_URL}/api/:path*` },
    { source: '/ws', destination: `${API_URL}/ws` },
  ],
};
