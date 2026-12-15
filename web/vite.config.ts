import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Built into impact/out/app so `python -m impact serve` serves it; no CDN or network at runtime.
export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  build: { outDir: '../impact/app', emptyOutDir: true },
})
