import assert from "node:assert/strict";
import { test } from "node:test";
import { reconnectWhenApiReady } from "./startup.js";

test("retries until the API answers, then reconnects", async () => {
  let attempts = 0;
  const reconnected: string[][] = [];

  await reconnectWhenApiReady({
    listOrgs: async () => {
      attempts += 1;
      if (attempts < 3) throw new Error("connect ECONNREFUSED");
      return ["org-1"];
    },
    reconnect: async (ids) => {
      reconnected.push(ids);
    },
    retryDelayMs: 1,
  });

  assert.equal(attempts, 3);
  assert.deepEqual(reconnected, [["org-1"]]);
});
