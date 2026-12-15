import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Flask backend serves the production build from frontend/build.
// During `npm run dev`, API and image requests are proxied to Flask.
const backend = process.env.IMAGE_SEARCH_BACKEND_URL || 'http://localhost:5000';

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: 'build',
  },
  server: {
    proxy: {
      '/createIndex': backend,
      '/deleteIndex': backend,
      '/loadEmbeddings': backend,
      '/searchImages': backend,
      '/images': backend,
    },
  },
});
