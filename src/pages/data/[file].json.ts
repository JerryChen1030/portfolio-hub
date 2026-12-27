import type { APIRoute } from 'astro';
import { inlineCount, LISTS, rest } from '../../lib/lists';
import { oecdRest } from '../../lib/oecd';

export async function getStaticPaths() {
  const long = Object.keys(LISTS).filter((k) => LISTS[k].length > inlineCount(k));
  const files = await Promise.all([...long.map((k) => rest(k)), oecdRest()]);
  return files.map((f) => ({ params: { file: f.name }, props: { body: f.body } }));
}
export const GET: APIRoute = ({ props }) => new Response(props.body, { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
