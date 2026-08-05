// Production build. Nginx proxies /api to the backend, so the relative
// path works without any host/port baked into the bundle.
export const environment = {
  production: true,
  apiBaseUrl: '/api',
};
