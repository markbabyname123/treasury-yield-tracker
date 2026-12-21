// 301 the old free address to the custom domain (same path and query).
// Only the exact old host is redirected; the custom domain, preview URLs and everything else pass through.
// _routes.json runs this function on every path (plus any API routes) so it costs almost no Functions requests.
const OLD_HOST = "treasury-yield-tracker.pages.dev";
const NEW_ORIGIN = "https://treasuryyieldtracker.com";
export function onRequest(context) {
  const u = new URL(context.request.url);
  if (u.hostname === OLD_HOST) return Response.redirect(NEW_ORIGIN + u.pathname + u.search, 301);
  return context.next();
}
