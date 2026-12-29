import type { components, paths } from './contracts.generated';

export type Schema = components['schemas'];
type JsonResult<Operation> = Operation extends { responses: infer Responses }
  ? Responses[Extract<keyof Responses, 200 | 202>] extends { content: { 'application/json': infer R } }
    ? R
    : never
  : never;

export type GetJSON<P extends keyof paths> = JsonResult<paths[P]['get']>;
export type PostJSON<P extends keyof paths> = JsonResult<paths[P]['post']>;
export type Query<P extends keyof paths, M extends 'get' | 'post'> =
  paths[P][M] extends { parameters: { query?: infer Q } } ? Q : never;
