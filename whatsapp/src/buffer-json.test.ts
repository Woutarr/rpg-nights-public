import test from "node:test";
import assert from "node:assert/strict";
import { BufferJSON } from "@whiskeysockets/baileys";

test("BufferJSON round-trip restores Buffers", () => {
  const payload = { noiseKey: { private: Buffer.from([1, 2, 3]) } };
  const raw = JSON.stringify(payload, BufferJSON.replacer);
  const revived = JSON.parse(raw, BufferJSON.reviver) as typeof payload;
  assert.ok(Buffer.isBuffer(revived.noiseKey.private));
  assert.deepEqual([...revived.noiseKey.private], [1, 2, 3]);
});