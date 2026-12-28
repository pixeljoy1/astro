import { getCollection } from 'astro:content'; import { toMarkdown } from '../../data/process';
export async function getStaticPaths() { return (await getCollection('process')).map((e) => ({ params: { slug: e.id }, props: { p: e.data } })); }
export const GET = ({ props, site }: { props: { p: Parameters<typeof toMarkdown>[0] }; site?: URL }) => new Response(toMarkdown(props.p, new URL(import.meta.env.BASE_URL.replace(/\/?$/, '/'), site).href), { headers: { 'Content-Type': 'text/markdown; charset=utf-8' } });
