import type { NextConfig } from 'next';
import { API_URL } from './lib/config.ts';

const config: NextConfig = {
  // The browser only talks to Next.js, so the API needs no CORS and can stay on localhost.
  rewrites: async () => [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }],
  poweredByHeader: false,
};

export default config;
