import {
  initAuthCreds,
  proto,
  type AuthenticationCreds,
  type SignalDataTypeMap,
} from "@whiskeysockets/baileys";
import { listKeys, setKey, getCreds, setCreds } from "./backend-client.js";

type SignalKey = keyof SignalDataTypeMap;

export async function useRemoteAuthState(orgId: string): Promise<{
  state: { creds: AuthenticationCreds; keys: ReturnType<typeof makeKeyStore> };
  saveCreds: () => Promise<void>;
}> {
  let creds = (await getCreds(orgId)) as AuthenticationCreds | null;
  if (!creds) {
    creds = initAuthCreds();
  }

  const keys = makeKeyStore(orgId);

  const saveCreds = async () => {
    await setCreds(orgId, creds as unknown as Record<string, unknown>);
  };

  return {
    state: { creds, keys },
    saveCreds,
  };
}

function makeKeyStore(orgId: string) {
  return {
    get: async <T extends SignalKey>(
      type: T,
      ids: string[],
    ): Promise<{ [id: string]: SignalDataTypeMap[T] }> => {
      const all = await listKeys(orgId, type);
      const byId = new Map(all.map((k) => [k.key_id, k.value]));
      const result: { [id: string]: SignalDataTypeMap[T] } = {};
      for (const id of ids) {
        const val = byId.get(id);
        if (val) {
          const restored =
            type === "app-state-sync-key"
              ? proto.Message.AppStateSyncKeyData.fromObject(val)
              : val;
          result[id] = restored as SignalDataTypeMap[T];
        }
      }
      return result;
    },
    set: async (data: {
      [T in keyof SignalDataTypeMap]?: {
        [id: string]: SignalDataTypeMap[T];
      };
    }): Promise<void> => {
      for (const type of Object.keys(data) as SignalKey[]) {
        const bucket = data[type];
        if (!bucket) continue;
        for (const [id, value] of Object.entries(bucket)) {
          await setKey(orgId, type, id, value as Record<string, unknown>);
        }
      }
    },
  };
}