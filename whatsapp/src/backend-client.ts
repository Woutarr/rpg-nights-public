import { BufferJSON } from "@whiskeysockets/baileys";
import { config } from "./config.js";

function reviveBaileys<T>(value: T): T {
  return JSON.parse(JSON.stringify(value), BufferJSON.reviver) as T;
}

function stringifyBaileys(value: unknown): string {
  return JSON.stringify(value, BufferJSON.replacer);
}

const headers = () => ({
  "Content-Type": "application/json",
  "X-Internal-Token": config.internalToken,
});

export async function listLinkedOrgs(): Promise<string[]> {
  const res = await fetch(`${config.apiUrl}/internal/whatsapp/linked-orgs`, {
    headers: headers(),
  });
  if (!res.ok) {
    throw new Error(`linked-orgs failed: ${res.status}`);
  }
  const body = (await res.json()) as { organization_ids: string[] };
  return body.organization_ids || [];
}

export async function getCreds(orgId: string): Promise<Record<string, unknown> | null> {
  const res = await fetch(`${config.apiUrl}/internal/whatsapp/${orgId}/creds`, {
    headers: headers(),
  });
  if (!res.ok) {
    throw new Error(`getCreds failed: ${res.status}`);
  }
  const body = (await res.json()) as { creds: Record<string, unknown> | null };
  return body.creds ? reviveBaileys(body.creds) : null;
}

export async function setCreds(
  orgId: string,
  creds: Record<string, unknown> | null,
): Promise<void> {
  const res = await fetch(`${config.apiUrl}/internal/whatsapp/${orgId}/creds`, {
    method: "PUT",
    headers: headers(),
    body: stringifyBaileys({ creds }),
  });
  if (!res.ok) {
    throw new Error(`setCreds failed: ${res.status}`);
  }
}

export async function listKeys(
  orgId: string,
  category?: string,
): Promise<Array<{ category: string; key_id: string; value: Record<string, unknown> }>> {
  const url = new URL(`${config.apiUrl}/internal/whatsapp/${orgId}/keys`);
  if (category) {
    url.searchParams.set("category", category);
  }
  const res = await fetch(url, { headers: headers() });
  if (!res.ok) {
    throw new Error(`listKeys failed: ${res.status}`);
  }
  const body = (await res.json()) as {
    keys: Array<{ category: string; key_id: string; value: Record<string, unknown> }>;
  };
  return (body.keys || []).map((row) => ({
    ...row,
    value: reviveBaileys(row.value),
  }));
}

export async function setKey(
  orgId: string,
  category: string,
  keyId: string,
  value: Record<string, unknown>,
): Promise<void> {
  const res = await fetch(`${config.apiUrl}/internal/whatsapp/${orgId}/keys`, {
    method: "PUT",
    headers: headers(),
    body: stringifyBaileys({ category, key_id: keyId, value }),
  });
  if (!res.ok) {
    throw new Error(`setKey failed: ${res.status}`);
  }
}

export async function postEvent(orgId: string, event: string): Promise<void> {
  const res = await fetch(`${config.apiUrl}/internal/whatsapp/${orgId}/events`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ event }),
  });
  if (!res.ok) {
    throw new Error(`postEvent failed: ${res.status}`);
  }
}