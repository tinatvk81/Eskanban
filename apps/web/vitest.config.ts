import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
    alias: { "server-only": path.resolve(__dirname, "src/test/server-only-stub.ts") },
    // WSL + fs on a Windows-mounted drive (/mnt/c/...) makes the first
    // require('jsdom') per worker process extremely slow (cold 9p I/O for
    // jsdom's large dependency tree -- confirmed ~2m10s real time, ~8s CPU
    // time). The defaults (test/hook timeout ~5s-10s, pool worker startup
    // ~60s) are tuned for native filesystems and fail here even though
    // nothing is actually hung.
    testTimeout: 180_000,
    hookTimeout: 180_000,
    teardownTimeout: 60_000,
    // Run test files in isolated VM contexts using a single worker thread.
    // This avoids repeated fork startup costs on the WSL mounted filesystem.
    pool: "vmThreads",
    maxWorkers: 1,
  },
});
