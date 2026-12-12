// Starts the daily auto-scheduler (web/lib/autopost.ts) once per server process (node runtime only).
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("./instrumentation-node");
  }
}
