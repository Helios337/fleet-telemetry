/** @type {import('next').NextConfig} */
module.exports = {
  reactStrictMode: true,
  typescript: { ignoreBuildErrors: true },
  eslint: { ignoreDuringBuilds: true },
  rewrites: async () => [
    { source: '/api/:path*', destination: 'http://api:8000/api/:path*' },
    { source: '/ws', destination: 'http://api:8000/ws' },
  ],
}