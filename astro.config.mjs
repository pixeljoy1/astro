import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
export default defineConfig({ site: 'https://pixeljoy1.github.io', base: '/astro', trailingSlash: 'always', integrations: [sitemap()] });
