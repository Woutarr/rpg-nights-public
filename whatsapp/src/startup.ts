type ReconnectOptions = {
  listOrgs: () => Promise<string[]>;
  reconnect: (orgIds: string[]) => Promise<void>;
  retryDelayMs?: number;
  onRetry?: (err: unknown) => void;
};

/** The API is often still starting (running migrations) when the sidecar comes up. */
export async function reconnectWhenApiReady({
  listOrgs,
  reconnect,
  retryDelayMs = 3_000,
  onRetry,
}: ReconnectOptions): Promise<number> {
  for (;;) {
    let orgIds: string[];
    try {
      orgIds = await listOrgs();
    } catch (err) {
      onRetry?.(err);
      await new Promise((resolve) => setTimeout(resolve, retryDelayMs));
      continue;
    }
    await reconnect(orgIds);
    return orgIds.length;
  }
}
