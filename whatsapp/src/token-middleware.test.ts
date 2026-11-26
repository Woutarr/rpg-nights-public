import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { createApp } from "./server.js";

test("rejects missing internal token", async () => {
  const app = createApp();
  const server = http.createServer(app);
  await new Promise<void>((resolve) => server.listen(0, resolve));
  const address = server.address();
  const port = typeof address === "object" && address ? address.port : 0;
  const res = await fetch(`http://127.0.0.1:${port}/sessions/org-1`);
  assert.equal(res.status, 403);
  server.close();
});