import test from "node:test";
import assert from "node:assert/strict";
import { classifyGroup } from "./group-classify.js";

test("classifyGroup marks announce and admin", () => {
  const g = classifyGroup(
    "1@g.us",
    "Announce",
    [{ id: "me@s.whatsapp.net", admin: "admin" }],
    "me@s.whatsapp.net",
    true,
    "parent@g.us",
  );
  assert.equal(g.isCommunityAnnounce, true);
  assert.equal(g.selfIsAdmin, true);
});