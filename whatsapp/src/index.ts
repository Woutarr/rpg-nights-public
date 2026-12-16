import { createApp } from "./server.js";
import { config } from "./config.js";
import { reconnectAllLinked } from "./session-manager.js";
import { listLinkedOrgs } from "./backend-client.js";
import pino from "pino";

const log = pino({ level: process.env.LOG_LEVEL || "info" });

// Baileys rejects some internal promises when a connection drops. One org's
// closed socket must not take down the sidecar.
process.on("unhandledRejection", (err) => {
  log.error({ err }, "Unhandled rejection");
});

async function bootstrap() {
  const app = createApp();
  app.listen(config.port, () => {
    log.info({ port: config.port }, "WhatsApp sidecar listening");
  });

  try {
    const orgIds = await listLinkedOrgs();
    await reconnectAllLinked(orgIds);
    log.info({ count: orgIds.length }, "Reconnect pass finished");
  } catch (err) {
    log.warn({ err }, "Initial reconnect skipped");
  }
}

bootstrap().catch((err) => {
  log.error(err, "Fatal startup error");
  process.exit(1);
});