// Optional Host services can appear after the bundle's own activation.
export function whenHostService(ctx, name, getService, register) {
  const service = getService(name);
  if (service) return register(ctx, service, getService);
  if (typeof ctx.inject !== 'function') return;
  return ctx.inject([name], child => {
    const lookup = key => { try { return child.get(key); } catch { return undefined; } };
    const service = lookup(name);
    if (service) return register(child, service, lookup);
  });
}
