import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
// One file per target. Leave a field out when it is not known: the site hides it.
export const collections = {
  targets: defineCollection({
    loader: glob({ pattern: '*.md', base: './src/content/targets' }),
    schema: ({ image }) => z.object({
      order: z.number(), name: z.string(), catalogue: z.string(), constellation: z.string(),
      ra: z.number(), dec: z.number(),
      // ly = distance in light years, map = picture layers in public/data for the 3D flight
      ly: z.number().optional(), map: z.string().optional(),
      image: image(), alt: z.string(), line: z.string(), night: z.string().optional(), colour: z.string(),
      distance: z.string().optional(), date: z.string().optional(), place: z.string().optional(),
      sky: z.string().optional(), filter: z.string().optional(), frames: z.string().optional(),
      total: z.string().optional(), gain: z.string().optional(), palettes: z.boolean().default(false),
      volume: z.string().optional(),
    }),
  }),
};
