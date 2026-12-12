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
    // Reuse a single forked process across all test files instead of
    // spawning a fresh worker (and paying the cold jsdom-import I/O cost)
    // per file/run. This does not change test isolation semantics within
    // a single vitest invocation -- it only avoids repeated worker spawns.
    pool: "forks",
  },
});
