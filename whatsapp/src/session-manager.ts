import makeWASocket, {
  DisconnectReason,
  fetchLatestBaileysVersion,
  makeCacheableSignalKeyStore,
  type WASocket,
} from "@whiskeysockets/baileys";
import { Boom } from "@hapi/boom";
import QRCode from "qrcode";
import { useRemoteAuthState } from "./auth-state.js";
import { classifyGroup } from "./group-classify.js";
import { postEvent } from "./backend-client.js";
import pino from "pino";

const logger = pino({ level: "silent" });
const log = pino({ level: process.env.LOG_LEVEL || "info" });

export type SessionPublic = {
  state: "linking" | "linked" | "disconnected" | "reconnect_needed";
  qr?: string;
  pairing_code?: string;
  phone?: string;
  error?: string;
};

type ManagedSession = {
  orgId: string;
  sock: WASocket | null;
  public: SessionPublic;
  reconnectAttempts: number;
  reconnectTimer?: ReturnType<typeof setTimeout>;
  pendingPairingPhone?: string;
  pairingRequested?: boolean;
  credsSaved?: Promise<void>;
};

/** Network-facing dependencies, replaced in tests. */
export const socketDeps = {
  makeSocket: makeWASocket,
  fetchVersion: fetchLatestBaileysVersion,
};

const sessions = new Map<string, ManagedSession>();
const RECONNECT_DELAYS_MS = [60_000, 300_000, 900_000];
const LINK_WAIT_MS = 20_000;

function getOrCreate(orgId: string): ManagedSession {
  let session = sessions.get(orgId);
  if (!session) {
    session = {
      orgId,
      sock: null,
      public: { state: "disconnected" },
      reconnectAttempts: 0,
    };
    sessions.set(orgId, session);
  }
  return session;
}

function preserveLinkingPublic(session: ManagedSession): SessionPublic {
  return {
    state: "linking",
    qr: session.public.qr,
    pairing_code: session.public.pairing_code,
    error: session.public.error,
  };
}

function waitForLinkPayload(session: ManagedSession, timeoutMs: number): Promise<void> {
  return new Promise((resolve) => {
    const started = Date.now();
    const tick = () => {
      const p = session.public;
      if (p.state === "linked") {
        resolve();
        return;
      }
      if (p.qr || p.pairing_code || p.error) {
        resolve();
        return;
      }
      if (Date.now() - started >= timeoutMs) {
        session.public = {
          ...p,
          state: "linking",
          error: p.error ?? "Timed out waiting for WhatsApp",
        };
        resolve();
        return;
      }
      setTimeout(tick, 200);
    };
    tick();
  });
}

/** Detach before ending: `end` reports the close synchronously. */
function closeSocket(session: ManagedSession): void {
  const sock = session.sock;
  session.sock = null;
  sock?.end(undefined);
}

async function openSocket(
  orgId: string,
  session: ManagedSession,
  options?: { pairingPhone?: string },
): Promise<void> {
  closeSocket(session);
  const pairingPhone = options?.pairingPhone ?? session.pendingPairingPhone;
  const { version } = await socketDeps.fetchVersion();
  // A reconnect right after pairing must read the creds that were just written.
  await session.credsSaved;
  const { state, saveCreds } = await useRemoteAuthState(orgId);
  // Another call may have opened a socket while this one was waiting.
  closeSocket(session);
  const sock = socketDeps.makeSocket({
    version,
    auth: {
      creds: state.creds,
      keys: makeCacheableSignalKeyStore(state.keys, logger),
    },
    printQRInTerminal: false,
    syncFullHistory: false,
  });
  session.sock = sock;
  if (session.public.state !== "linked") {
    session.public = preserveLinkingPublic(session);
    session.public.state = "linking";
  }

  // Replaced and logged-out sockets must not touch the session any more.
  const isStale = () => sessions.get(orgId) !== session || session.sock !== sock;

  sock.ev.on("creds.update", () => {
    if (isStale()) return;
    session.credsSaved = saveCreds().catch((err) => {
      log.error({ err, orgId }, "Saving WhatsApp creds failed");
    });
  });

  sock.ev.on("connection.update", async (update) => {
    if (isStale()) return;
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      session.public = {
        ...preserveLinkingPublic(session),
        state: "linking",
        qr: await QRCode.toDataURL(qr),
      };
      if (
        pairingPhone &&
        !state.creds.registered &&
        !session.pairingRequested
      ) {
        session.pairingRequested = true;
        const normalized = pairingPhone.replace(/\D/g, "");
        try {
          const code = await sock.requestPairingCode(normalized);
          session.public = {
            ...session.public,
            pairing_code: code,
          };
        } catch (err) {
          session.public = {
            ...session.public,
            error: err instanceof Error ? err.message : "pairing failed",
          };
        }
      }
    }
    if (connection === "open") {
      session.public = {
        state: "linked",
        phone: state.creds.me?.id?.split(":")[0],
      };
      session.reconnectAttempts = 0;
      session.pendingPairingPhone = undefined;
      session.pairingRequested = false;
      await postEvent(orgId, "connected").catch(() => undefined);
    }
    if (connection === "close") {
      const code = (lastDisconnect?.error as Boom | undefined)?.output?.statusCode;
      const loggedOut = code === DisconnectReason.loggedOut;
      const restartRequired = code === DisconnectReason.restartRequired;
      session.sock = null;
      if (loggedOut) {
        session.public = { state: "disconnected" };
        session.pendingPairingPhone = undefined;
        session.pairingRequested = false;
        await postEvent(orgId, "logged_out").catch(() => undefined);
        return;
      }
      // WhatsApp asks for this right after pairing: reopen at once.
      if (restartRequired) {
        openSocket(orgId, session, { pairingPhone }).catch((err) => {
          session.public = {
            ...preserveLinkingPublic(session),
            state: "linking",
            error: err instanceof Error ? err.message : "reconnect failed",
          };
        });
        return;
      }
      // `account` is set once a device has been paired; without it the user is still linking.
      const wasLinking =
        !state.creds.account &&
        (session.public.state === "linking" || Boolean(pairingPhone));
      if (wasLinking) {
        session.public = preserveLinkingPublic(session);
        session.public.state = "linking";
        return;
      }
      session.public = { state: "disconnected" };
      scheduleReconnect(orgId, session);
    }
  });
}

function scheduleReconnect(orgId: string, session: ManagedSession): void {
  if (session.reconnectTimer) {
    clearTimeout(session.reconnectTimer);
  }
  if (session.reconnectAttempts >= RECONNECT_DELAYS_MS.length) {
    session.public = { state: "reconnect_needed" };
    void postEvent(orgId, "disconnected").catch(() => undefined);
    return;
  }
  const delay = RECONNECT_DELAYS_MS[session.reconnectAttempts];
  session.reconnectAttempts += 1;
  session.reconnectTimer = setTimeout(() => {
    openSocket(orgId, session).catch((err) => {
      session.public = {
        state: "reconnect_needed",
        error: err instanceof Error ? err.message : "reconnect failed",
      };
      void postEvent(orgId, "disconnected").catch(() => undefined);
    });
  }, delay);
}

export async function startLink(
  orgId: string,
  method: "qr" | "pairing",
  phone?: string,
): Promise<SessionPublic> {
  const session = getOrCreate(orgId);
  if (session.reconnectTimer) {
    clearTimeout(session.reconnectTimer);
    session.reconnectTimer = undefined;
  }
  session.reconnectAttempts = 0;
  session.pairingRequested = false;
  session.pendingPairingPhone = method === "pairing" ? phone : undefined;
  session.public = { state: "linking" };
  if (method === "pairing" && !phone) {
    session.public.error = "phone required for pairing";
    return { ...session.public };
  }
  try {
    await openSocket(orgId, session, {
      pairingPhone: method === "pairing" ? phone : undefined,
    });
    await waitForLinkPayload(session, LINK_WAIT_MS);
  } catch (err) {
    session.public = {
      state: "linking",
      error: err instanceof Error ? err.message : "link failed",
    };
  }
  return { ...session.public };
}

export function getSession(orgId: string): SessionPublic {
  const session = sessions.get(orgId);
  if (!session) {
    return { state: "disconnected" };
  }
  return { ...session.public };
}

export async function listGroups(orgId: string) {
  const session = sessions.get(orgId);
  if (!session?.sock || session.public.state !== "linked") {
    throw new Error("Session not linked");
  }
  const sock = session.sock;
  const chats = await sock.groupFetchAllParticipating();
  const selfJid = sock.authState.creds.me?.id;
  if (!selfJid) {
    throw new Error("Missing self jid");
  }
  const selfLid = sock.authState.creds.me?.lid;
  const groups = Object.values(chats).map((g) => {
    const meta = g as {
      isCommunityAnnounce?: boolean;
      linkedParent?: string;
    };
    return classifyGroup(
      g.id,
      g.subject,
      g.participants as Array<{ id: string; admin?: string | null }>,
      selfJid,
      meta.isCommunityAnnounce,
      meta.linkedParent,
      selfLid,
    );
  });
  return { groups };
}

export async function sendToGroup(orgId: string, jid: string, text: string) {
  const session = sessions.get(orgId);
  if (!session?.sock || session.public.state !== "linked") {
    throw new Error("Session not linked");
  }
  await session.sock.sendMessage(jid, { text });
}

export async function logoutSession(orgId: string) {
  const session = sessions.get(orgId);
  // Forget the session first, so the close caused by logging out is ignored.
  sessions.delete(orgId);
  if (session?.reconnectTimer) {
    clearTimeout(session.reconnectTimer);
  }
  await session?.sock?.logout();
}

export async function reconnectAllLinked(orgIds: string[]) {
  for (const orgId of orgIds) {
    const session = getOrCreate(orgId);
    if (session.public.state === "linked" || session.sock) {
      continue;
    }
    try {
      await openSocket(orgId, session);
    } catch {
      session.public = { state: "reconnect_needed" };
    }
  }
}