import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';

export default defineConfig({
  plugins: [react()],
  // In development the page comes from Vite and the simulation from server.py.
  server: {port: 5173, strictPort: true, proxy: {'/ws': {target: 'ws://localhost:8000', ws: true}}},
  build: {chunkSizeWarningLimit: 1600},
});
