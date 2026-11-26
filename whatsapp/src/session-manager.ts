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
};

const sessions = new Map<string, ManagedSession>();
const RECONNECT_DELAYS_MS = [60_000, 300_000, 900_000];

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

async function openSocket(
  orgId: string,
  session: ManagedSession,
  options?: { pairingPhone?: string },
): Promise<void> {
  if (session.sock) {
    session.sock.end(undefined);
    session.sock = null;
  }
  const { version } = await fetchLatestBaileysVersion();
  const { state, saveCreds } = await useRemoteAuthState(orgId);
  const sock = makeWASocket({
    version,
    auth: {
      creds: state.creds,
      keys: makeCacheableSignalKeyStore(state.keys, logger),
    },
    printQRInTerminal: false,
    syncFullHistory: false,
  });
  session.sock = sock;
  session.public.state = "linking";

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", async (update) => {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      session.public.qr = await QRCode.toDataURL(qr);
    }
    if (connection === "open") {
      session.public = {
        state: "linked",
        phone: state.creds.me?.id?.split(":")[0],
      };
      session.reconnectAttempts = 0;
      await postEvent(orgId, "connected").catch(() => undefined);
    }
    if (connection === "close") {
      const code = (lastDisconnect?.error as Boom | undefined)?.output?.statusCode;
      const loggedOut = code === DisconnectReason.loggedOut;
      session.sock = null;
      if (loggedOut) {
        session.public = { state: "disconnected" };
        await postEvent(orgId, "logged_out").catch(() => undefined);
        return;
      }
      session.public = { state: "disconnected" };
      scheduleReconnect(orgId, session);
    }
  });

  if (options?.pairingPhone && !state.creds.registered) {
    const normalized = options.pairingPhone.replace(/\D/g, "");
    try {
      const code = await sock.requestPairingCode(normalized);
      session.public.pairing_code = code;
    } catch (err) {
      session.public.error = err instanceof Error ? err.message : "pairing failed";
    }
  }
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
  session.public = { state: "linking" };
  if (method === "pairing" && !phone) {
    session.public.error = "phone required for pairing";
    return { ...session.public };
  }
  await openSocket(orgId, session, {
    pairingPhone: method === "pairing" ? phone : undefined,
  });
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
  if (session?.sock) {
    await session.sock.logout();
    session.sock = null;
  }
  sessions.delete(orgId);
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