import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import basicSsl from '@vitejs/plugin-basic-ssl'
import cssInjectedByJsPlugin from 'vite-plugin-css-injected-by-js'

const isLooker = process.env.VITE_TARGET === 'looker';

// https://vite.dev/config/
export default defineConfig({
  plugins: isLooker ? [react(), basicSsl(), cssInjectedByJsPlugin()] : [react()],
  build: isLooker ? {
    rollupOptions: {
      output: {
        entryFileNames: `bundle.js`,
        chunkFileNames: `bundle.js`,
        assetFileNames: `[name].[ext]`
      }
    }
  } : {},
  server: {
    port: isLooker ? 8080 : 5173,
    https: isLooker,
    cors: true
  },
  preview: {
    port: isLooker ? 8080 : 5173,
    https: isLooker,
    cors: true
  }
})
