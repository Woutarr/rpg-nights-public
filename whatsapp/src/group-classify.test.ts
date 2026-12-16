import test from "node:test";
import assert from "node:assert/strict";
import { classifyGroup } from "./group-classify.js";

test("classifyGroup marks announce and admin", () => {
  const g = classifyGroup(
    "1@g.us",
    "Announce",
    [{ id: "31612345678@s.whatsapp.net", admin: "admin" }],
    "31612345678:99@s.whatsapp.net",
    true,
    "parent@g.us",
  );
  assert.equal(g.isCommunityAnnounce, true);
  assert.equal(g.selfIsAdmin, true);
});

test("admin check normalizes device suffix", () => {
  const g = classifyGroup(
    "1@g.us",
    "G",
    [{ id: "31612345678@s.whatsapp.net", admin: "admin" }],
    "31612345678:22@s.whatsapp.net",
  );
  assert.equal(g.selfIsAdmin, true);
});
test("classifyGroup counts participants", () => {
  const g = classifyGroup(
    "1@g.us",
    "Announce",
    [{ id: "31612345678@s.whatsapp.net" }, { id: "31600000000@s.whatsapp.net" }],
    "31612345678@s.whatsapp.net",
  );
  assert.equal(g.participantCount, 2);
});
