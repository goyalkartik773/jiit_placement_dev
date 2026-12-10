import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev/preview server pinned to 5173: that is the origin the backend allows by
// default when `Cors:AllowedOrigins` is unset (see backend/Program.cs).
// Production builds use VITE_API_BASE_URL="" so the browser calls same-origin
// /api/... through the reverse proxy and CORS never applies.
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
  preview: {
    port: 5173,
    strictPort: true,
  },
});
