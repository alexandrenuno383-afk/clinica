/** Só caminhos internos ("/consultas"), nunca "//site.com" ou "https://...": sem open redirect. */
export function nextPath(next: unknown): string {
  return typeof next === 'string' && next.startsWith('/') && !next.startsWith('//') ? next : '/'
}
