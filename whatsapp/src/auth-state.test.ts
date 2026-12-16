import assert from "node:assert/strict";
import { test } from "node:test";
import { proto } from "@whiskeysockets/baileys";
import { useRemoteAuthState } from "./auth-state.js";

test("app state sync keys are restored as protobuf messages", async () => {
  globalThis.fetch = (async (url: string | URL) => {
    const isKeys = new URL(url).pathname.endsWith("/keys");
    return new Response(
      JSON.stringify(
        isKeys
          ? { keys: [{ category: "app-state-sync-key", key_id: "a", value: { keyData: "AAAA" } }] }
          : { creds: null },
      ),
    );
  }) as typeof fetch;

  const { state } = await useRemoteAuthState("org");
  const found = await state.keys.get("app-state-sync-key", ["a"]);

  assert.ok(found.a instanceof proto.Message.AppStateSyncKeyData);
});
