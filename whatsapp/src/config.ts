export const config = {
  port: Number(process.env.PORT || 3001),
  apiUrl: (process.env.API_URL || "http://sl-api:8000").replace(/\/$/, ""),
  internalToken: process.env.WHATSAPP_INTERNAL_TOKEN || "change-me-whatsapp-internal",
};