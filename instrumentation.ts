export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs" && process.env.ENABLE_SYNC_CRON === "true") {
    const { startSyncCron } = await import("./lib/cron");
    startSyncCron();
  }
}
