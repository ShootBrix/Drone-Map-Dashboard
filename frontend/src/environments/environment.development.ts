// Dev build (ng serve). proxy.conf.json forwards /api to
// http://localhost:8000, so the relative path avoids CORS entirely.
export const environment = {
  production: false,
  apiBaseUrl: '/api',
};
