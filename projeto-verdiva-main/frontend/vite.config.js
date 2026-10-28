import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Endereço do Flask; mude com VERDIVA_API_URL se ele não estiver na porta 5000.
const API_URL = process.env.VERDIVA_API_URL || 'http://127.0.0.1:5000';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: API_URL,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  preview: {
    proxy: {
      '/api': {
        target: API_URL,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
});
