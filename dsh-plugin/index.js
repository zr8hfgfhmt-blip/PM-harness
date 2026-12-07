import { installHub } from './hub.js';

export const inject = [];

function getOptionalService(ctx, name) {
  try {
    return typeof ctx.get === 'function' ? ctx.get(name) : ctx[name];
  } catch {
    return undefined;
  }
}

export function apply(ctx) {
  const lookup = name => getOptionalService(ctx, name);
  const hub = installHub(ctx, lookup);
  ctx.effect?.(() => () => {}, 'dsh-project-manager:installed');
  return hub;
}

export default { inject, apply };
