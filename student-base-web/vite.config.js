import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    proxy: {
      '/students': 'http://127.0.0.1:8000',
      '/risk-map': 'http://127.0.0.1:8000',
      '/upload-students': 'http://127.0.0.1:8000',
      '/admin': 'http://127.0.0.1:8000',
      '/rag': 'http://127.0.0.1:8000',
    }
  }
})
