import express, { type Request, type Response, type NextFunction } from "express";
import { config } from "./config.js";
import {
  getSession,
  listGroups,
  logoutSession,
  sendToGroup,
  startLink,
} from "./session-manager.js";

export function createApp() {
  const app = express();
  app.use(express.json());

  app.use((req: Request, res: Response, next: NextFunction) => {
    const token = req.header("X-Internal-Token");
    if (token !== config.internalToken) {
      res.status(403).json({ error: "Forbidden" });
      return;
    }
    next();
  });

  app.post("/sessions/:orgId/link", async (req, res) => {
    try {
      const method = req.body?.method === "pairing" ? "pairing" : "qr";
      const phone = req.body?.phone as string | undefined;
      const status = await startLink(req.params.orgId, method, phone);
      res.json(status);
    } catch (err) {
      res.status(500).json({
        error: err instanceof Error ? err.message : "link failed",
      });
    }
  });

  app.get("/sessions/:orgId", (req, res) => {
    res.json(getSession(req.params.orgId));
  });

  app.get("/sessions/:orgId/groups", async (req, res) => {
    try {
      const groups = await listGroups(req.params.orgId);
      res.json(groups);
    } catch (err) {
      res.status(400).json({
        error: err instanceof Error ? err.message : "groups failed",
      });
    }
  });

  app.post("/sessions/:orgId/send", async (req, res) => {
    try {
      const { jid, text } = req.body || {};
      if (!jid || !text) {
        res.status(400).json({ error: "jid and text required" });
        return;
      }
      await sendToGroup(req.params.orgId, jid, text);
      res.status(204).send();
    } catch (err) {
      res.status(500).json({
        error: err instanceof Error ? err.message : "send failed",
      });
    }
  });

  app.delete("/sessions/:orgId", async (req, res) => {
    try {
      await logoutSession(req.params.orgId);
      res.status(204).send();
    } catch (err) {
      res.status(500).json({
        error: err instanceof Error ? err.message : "logout failed",
      });
    }
  });

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  return app;
}