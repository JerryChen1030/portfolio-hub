import type { APIRoute } from 'astro';
import { inlineCount, LISTS, rest } from '../../lib/lists';

export async function getStaticPaths() {
  const long = Object.keys(LISTS).filter((k) => LISTS[k].length > inlineCount(k));
  return Promise.all(long.map(async (k) => { const f = await rest(k); return { params: { file: f.name }, props: { body: f.body } }; }));
}
export const GET: APIRoute = ({ props }) => new Response(props.body, { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
