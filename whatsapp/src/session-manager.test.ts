import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { beforeEach, test } from "node:test";
import {
  getSession,
  logoutSession,
  reconnectAllLinked,
  sendToGroup,
  socketDeps,
  startLink,
} from "./session-manager.js";

type FakeSocket = { ev: EventEmitter; ended: boolean; end: () => void };

const sockets: FakeSocket[] = [];
const requests: string[] = [];

function makeFakeSocket() {
  const ev = new EventEmitter();
  const sock = {
    ev,
    ended: false,
    // Like Baileys, ending a socket reports the close synchronously.
    end() {
      sock.ended = true;
      ev.emit("connection.update", { connection: "close" });
    },
    async logout() {
      ev.emit("connection.update", {
        connection: "close",
        lastDisconnect: { error: { output: { statusCode: 401 } } },
      });
    },
    async sendMessage() {},
  };
  sockets.push(sock);
  queueMicrotask(() => ev.emit("connection.update", { qr: `qr-${sockets.length}` }));
  return sock;
}

socketDeps.makeSocket = makeFakeSocket as unknown as typeof socketDeps.makeSocket;
socketDeps.fetchVersion = async () => ({ version: [2, 3000, 0], isLatest: true });

globalThis.fetch = (async (url: string | URL, init?: RequestInit) => {
  requests.push(`${init?.method ?? "GET"} ${new URL(url).pathname}`);
  return new Response(JSON.stringify({ creds: null, keys: [] }));
}) as typeof fetch;

const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

beforeEach(() => {
  sockets.length = 0;
  requests.length = 0;
});

test("events from a replaced socket are ignored", async () => {
  await startLink("org-replaced", "qr");
  await startLink("org-replaced", "qr");
  const [old, current] = sockets;
  assert.equal(old.ended, true);

  current.ev.emit("connection.update", { connection: "open" });
  old.ev.emit("connection.update", { connection: "close" });
  old.ev.emit("creds.update", {});
  await settle();

  assert.equal(getSession("org-replaced").state, "linked");
  assert.equal(requests.filter((r) => r.startsWith("PUT")).length, 0);
  await sendToGroup("org-replaced", "group", "hello");
});

test("two link requests at once leave only one socket open", async () => {
  await Promise.all([startLink("org-race", "qr"), startLink("org-race", "qr")]);

  assert.equal(sockets.filter((s) => !s.ended).length, 1);
});

test("logging out from the app reports no event", async () => {
  await startLink("org-logout", "qr");
  sockets[0].ev.emit("connection.update", { connection: "open" });
  await settle();
  requests.length = 0;

  await logoutSession("org-logout");
  await settle();

  assert.deepEqual(requests, []);
  assert.equal(getSession("org-logout").state, "disconnected");
});

test("a linked session that drops while reconnecting is retried, not left linking", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = (async () =>
    new Response(JSON.stringify({ creds: { account: {} }, keys: [] }))) as typeof fetch;
  try {
    await reconnectAllLinked(["org-drop"]);
    await settle();
    sockets[0].ev.emit("connection.update", { connection: "close" });
    await settle();

    assert.equal(getSession("org-drop").state, "disconnected");
    await logoutSession("org-drop"); // clears the pending retry timer
  } finally {
    globalThis.fetch = original;
  }
});
