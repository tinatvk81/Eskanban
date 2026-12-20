import { access, cp, mkdir } from "node:fs/promises";
import path from "node:path";

const root = process.cwd();

const webDir = path.join(root, "apps", "web");

const standaloneRoot = path.join(
  webDir,
  ".next",
  "standalone"
);

// Actual Next.js standalone application directory in this monorepo.
const standaloneAppDir = path.join(
  standaloneRoot,
  "apps",
  "web"
);

const serverPath = path.join(
  standaloneAppDir,
  "server.js"
);

async function exists(filePath) {
  try {
    await access(filePath);
    return true;
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

async function copyDirectory(source, destination) {
  if (!(await exists(source))) {
    console.log(`Skipping missing directory: ${source}`);
    return;
  }

  await mkdir(path.dirname(destination), {
    recursive: true,
  });

  await cp(source, destination, {
    recursive: true,
    force: true,
  });

  console.log(`Copied: ${source}`);
}

// Do not rebuild during application startup.
if (!(await exists(serverPath))) {
  throw new Error(
    `Next.js standalone server not found: ${serverPath}. ` +
    "The application must be built before startup."
  );
}

// Copy static assets into the nested application directory.
await copyDirectory(
  path.join(webDir, ".next", "static"),
  path.join(standaloneAppDir, ".next", "static")
);

await copyDirectory(
  path.join(webDir, "public"),
  path.join(standaloneAppDir, "public")
);

console.log("Next.js standalone deployment is ready.");