import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
// One file per target. Leave a field out when it is not known: the site hides it.
export const collections = {
  // How each picture was processed. One JSON file per target, named like the target.
  process: defineCollection({ loader: glob({ pattern: '*.json', base: './src/content/process' }), schema: z.object({ order: z.number(), title: z.string(), look: z.string(), intro: z.string(), honest: z.string().optional(), three: z.boolean().default(false),
    steps: z.array(z.object({ t: z.string(), d: z.string(), cmd: z.string().optional(), files: z.array(z.string()).optional(), note: z.string().optional() })) }) }),
  targets: defineCollection({
    loader: glob({ pattern: '*.md', base: './src/content/targets' }),
    schema: ({ image }) => z.object({
      order: z.number(), name: z.string(), catalogue: z.string(), constellation: z.string(),
      ra: z.number(), dec: z.number(),
      // ly = distance in light years, map = picture layers in public/data for the 3D flight
      ly: z.number().optional(), finale: z.boolean().default(false), map: z.string().optional(), /* where the top of the picture points, in degrees from north towards east */ turn: z.number().default(0),
      image: image(), /* name of the main version, when there are several */ imageTitle: z.string().optional(), alt: z.string(), line: z.string(), night: z.string().optional(), colour: z.string(),
      distance: z.string().optional(), /* month and year only */ date: z.string().optional(), place: z.string().optional(),
      sky: z.string().optional(), filter: z.string().optional(), frames: z.string().optional(),
      total: z.string().optional(), gain: z.string().optional(), palettes: z.boolean().default(false),
      volume: z.string().optional(), /* one line on the shape of the 3D view */ depth: z.string().optional(),
      // compare = two pictures of the same field, already lined up. others = more pictures of this target.
      compare: z.object({ title: z.string(), before: image(), after: image(), beforeLabel: z.string(), afterLabel: z.string(), text: z.string() }).optional(),
      others: z.array(z.object({ image: image(), title: z.string(), alt: z.string(), text: z.string() })).optional(),
    }),
  }),
};
