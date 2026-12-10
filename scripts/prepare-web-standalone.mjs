import { access, cp, mkdir } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import path from "node:path";

const root = process.cwd();
const webDir = path.join(root, "apps", "web");
const standaloneDir = path.join(webDir, ".next", "standalone");
const serverPath = path.join(standaloneDir, "server.js");

async function exists(filePath) {
  try {
    await access(filePath);
    return true;
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

// Build Next.js if the deployment system has not built it yet.
if (!(await exists(serverPath))) {
  const result = spawnSync(
    "npm",
    ["run", "build"],
    {
      cwd: root,
      stdio: "inherit"
    }
  );

  if (result.error) throw result.error;
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

async function copyDirectory(source, destination) {
  if (!(await exists(source))) return;

  await mkdir(path.dirname(destination), {
    recursive: true
  });

  await cp(source, destination, {
    recursive: true,
    force: true
  });
}

// Next standalone does not include these assets automatically.
await copyDirectory(
  path.join(webDir, ".next", "static"),
  path.join(standaloneDir, ".next", "static")
);

await copyDirectory(
  path.join(webDir, "public"),
  path.join(standaloneDir, "public")
);

console.log("Next.js standalone deployment is ready.");