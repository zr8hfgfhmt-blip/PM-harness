import { installHub } from './hub.js';
import { installNativeSkills } from './native-skills.js';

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
  const executeSkill = installNativeSkills(ctx, lookup);
  const hub = installHub(ctx, lookup, { executeSkill });
  ctx.effect?.(() => () => {}, 'dsh-project-manager:installed');
  return hub;
}

export default { inject, apply };
