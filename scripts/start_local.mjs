// Runs MediGuard without Docker, for START-MEDIGUARD.bat: one SQLite file, the API and the website.
// Everything it stores goes to ~/.mediguard/local, outside this folder.
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { homedir } from "node:os";
import { join } from "node:path";

const LISTS = ["backend/requirements.txt", "backend/requirements-ai.txt"];

export async function startLocal({ root, venv, python, run, createEnvFile, isWindows }) {
  const data = process.env.MEDIGUARD_LOCAL ?? join(homedir(), ".mediguard", "local");
  mkdirSync(join(data, "photos"), { recursive: true });

  createEnvFile();
  installPython();
  installWebsite();

  const [web, api] = [await freePort(5173), await freePort(8010)];
  const address = `http://localhost:${web}`;
  const env = {
    ...process.env,
    DATABASE_URL: `sqlite:///${join(data, "mediguard.db").replaceAll("\\", "/")}`,
    STORAGE_DIR: join(data, "photos"),
    APP_ENV: "development",
    FRONTEND_ORIGIN: address,
    FRONTEND_PORT: String(web),
    BACKEND_PORT: String(api),
  };
  const backend = join(root, "backend");
  step("Preparing the database");
  run(python, ["-m", "alembic", "upgrade", "head"], { cwd: backend, env });
  run(python, ["-m", "app.database.seed"], { cwd: backend, env });

  step("Building the website");
  const site = { cwd: join(root, "frontend"), env };
  const vite = join(root, "frontend/node_modules/vite/bin/vite.js");
  run(process.execPath, [vite, "build", "--logLevel", "warn"], site);

  step("Starting the API and the website");
  const servers = [
    spawn(
      python,
      ["-m", "uvicorn", "app.main:create_app", "--factory", "--no-access-log", "--port", String(api)],
      { cwd: backend, env, stdio: "inherit" },
    ),
    // It passes /api on to the API, as the development server does.
    spawn(process.execPath, [vite, "preview", "--port", String(web), "--strictPort", "--logLevel", "warn"], {
      ...site,
      stdio: "inherit",
    }),
  ];
  // If one of them ends, the other is of no use.
  let stopping = false;
  const stop = (code) => {
    if (stopping) return;
    stopping = true;
    for (const server of servers) server.kill();
    process.exitCode = code;
  };
  for (const server of servers) {
    server.on("error", (error) => {
      console.error(`Could not start: ${error.message}`);
      stop(1);
    });
    server.on("exit", (code) => stop(code ?? 0));
  }
  for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => stop(0));

  const waitFor = (url) => answers(url, () => stopping);
  if (!(await waitFor(`http://127.0.0.1:${api}/api/health`)) || !(await waitFor(address))) {
    console.error("MediGuard did not start. The messages above say why.");
    stop(1);
    process.exitCode = 1;
    return;
  }
  step(`MediGuard is running at ${address}`);
  console.log("The demo accounts are on the sign-in page. Close this window to stop MediGuard.");
  if (process.env.MEDIGUARD_NO_BROWSER) return;
  const [opener, words] = isWindows ? ["explorer.exe", [address]] : ["xdg-open", [address]];
  spawn(opener, words, { stdio: "ignore", detached: true })
    .on("error", () => {}) // the address is on the screen anyway
    .unref();

  function installPython() {
    const wanted = createHash("sha256");
    for (const list of LISTS) wanted.update(readFileSync(join(root, list)));
    const mark = join(venv, ".mediguard-installed");
    const version = wanted.digest("hex");
    if (existsSync(python) && existsSync(mark) && readFileSync(mark, "utf8") === version) return;
    step("Installing the Python packages. The first time this takes a few minutes");
    if (!existsSync(python)) run(isWindows ? "python" : "python3", ["-m", "venv", venv]);
    run(python, [
      ...["-m", "pip", "install", "--disable-pip-version-check", "--quiet"],
      ...LISTS.flatMap((list) => ["-r", list]),
    ]);
    writeFileSync(mark, version);
  }

  function installWebsite() {
    // Also after an update that needs a new package.
    const { dependencies, devDependencies } = JSON.parse(readFileSync(join(root, "frontend/package.json"), "utf8"));
    const packages = Object.keys({ ...dependencies, ...devDependencies });
    if (packages.every((name) => existsSync(join(root, "frontend/node_modules", name, "package.json")))) return;
    step("Installing the website packages");
    run(process.execPath, [process.env.npm_execpath, "--prefix", "frontend", "ci"]);
  }
}

const step = (text) => console.log(`\n${text}`);

/** The wanted port, or the next one that is free, such as when the Docker version is running. */
async function freePort(wanted) {
  for (let port = wanted; port < wanted + 50; port += 1) {
    const free = await Promise.all(["127.0.0.1", "::1"].map((host) => canListen(port, host)));
    if (free.every(Boolean)) return port;
  }
  throw new Error(`No free port from ${wanted} on.`);
}

const canListen = (port, host) =>
  new Promise((resolve) => {
    const server = createServer();
    server.once("error", (error) => resolve(error.code === "EADDRNOTAVAIL")); // no IPv6 here
    server.listen(port, host, () => server.close(() => resolve(true)));
  });

async function answers(address, gaveUp) {
  for (const end = Date.now() + 90_000; Date.now() < end && !gaveUp(); ) {
    if (await fetch(address).then(({ ok }) => ok, () => false)) return true;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  return false;
}
