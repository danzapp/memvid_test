/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    // In produzione/Docker, le chiamate API vengono gestite tramite NEXT_PUBLIC_API_BASE
    // In sviluppo locale, usiamo il proxy
    if (process.env.NODE_ENV === 'development') {
      return [
        {
          source: '/api/:path*',
          destination: `${process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:9000'}/api/:path*`,
        },
      ];
    }
    return [];
  },
};

module.exports = nextConfig;

