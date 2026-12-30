// Runs MediGuard for START-MEDIGUARD.bat: MySQL, the API and the website.
// MySQL is the one that already answers on MYSQL_PORT, or the "mysql" service of docker-compose.yml.
// Photos go to ~/.mediguard/local, outside this folder. MEDIGUARD_SQLITE=1 uses one SQLite file
// there in place of MySQL, for a computer without Docker.
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { connect, createServer } from "node:net";
import { homedir } from "node:os";
import { join } from "node:path";

const LISTS = ["requirements.txt", "requirements-ai.txt"];
// YOLOv8 finds the package in a photo. PyTorch comes in the build for processors, which is much smaller. ultralytics
// asks for opencv-python, which clashes with the headless OpenCV used here. The versions are those of the Dockerfile.
export const PYTORCH = ["torch==2.16.0", "torchvision==0.29.2", "--index-url", "https://download.pytorch.org/whl/cpu"];
export const YOLO = ["--no-deps", "ultralytics==8.4.249"];

export async function startLocal({ root, venv, python, run, createEnvFile, isWindows }) {
  const data = process.env.MEDIGUARD_LOCAL ?? join(homedir(), ".mediguard", "local");
  mkdirSync(join(data, "photos"), { recursive: true });

  createEnvFile();
  installPython();
  installWebsite();

  const database = process.env.MEDIGUARD_SQLITE ? sqlite() : await mysql();
  if (!database) {
    process.exitCode = 1;
    return;
  }

  const [web, api] = [await freePort(5173), await freePort(8010)];
  const address = `http://localhost:${web}`;
  const env = {
    ...process.env,
    ...database,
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

  function sqlite() {
    return { DATABASE_URL: `sqlite:///${join(data, "mediguard.db").replaceAll("\\", "/")}` };
  }

  async function mysql() {
    const written = readFileSync(join(root, ".env"), "utf8").match(/^MYSQL_PORT=(\d+)/m)?.[1];
    const port = process.env.MYSQL_PORT ?? written ?? "3307";
    // An empty DATABASE_URL would be read as an address, so it is taken out.
    delete process.env.DATABASE_URL;
    if (await isOpen(port)) {
      step(`Using the MySQL that runs on port ${port}`);
    } else {
      step("Starting MySQL");
      const docker = spawnSync("docker", ["info"], { stdio: "ignore" });
      if (docker.status !== 0) {
        console.error(
          docker.error
            ? "MediGuard keeps its data in MySQL, which runs in Docker Desktop. Install Docker Desktop, start it, and open MediGuard again."
            : "Docker Desktop is not running. Start it, wait until it says that it is running, and open MediGuard again.",
        );
        console.error("Without Docker: see \"MySQL without Docker\" in README.md.");
        return null;
      }
      const env = { ...process.env, MYSQL_PORT: port };
      run("docker", ["compose", "up", "--detach", "--wait", "mysql"], { env });
    }
    if (existsSync(join(data, "mediguard.db"))) {
      console.log(
        `Accounts and checks from before MySQL are still in ${join(data, "mediguard.db")}. They are not shown now.`,
      );
    }
    return { DB_HOST: "127.0.0.1", MYSQL_PORT: port };
  }

  function installPython() {
    const wanted = createHash("sha256");
    for (const list of LISTS) wanted.update(readFileSync(join(root, list)));
    wanted.update([...PYTORCH, ...YOLO].join(" "));
    const mark = join(venv, ".mediguard-installed");
    const version = wanted.digest("hex");
    if (existsSync(python) && existsSync(mark) && readFileSync(mark, "utf8") === version) return;
    step("Installing the Python packages. The first time this takes a few minutes");
    if (!existsSync(python)) run(isWindows ? "python" : "python3", ["-m", "venv", venv]);
    const pip = ["-m", "pip", "install", "--disable-pip-version-check", "--quiet"];
    run(python, [...pip, ...PYTORCH]);
    run(python, [...pip, ...LISTS.flatMap((list) => ["-r", list])]);
    run(python, [...pip, ...YOLO]);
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

const isOpen = (port) =>
  new Promise((resolve) => {
    const socket = connect(Number(port), "127.0.0.1");
    socket.once("connect", () => {
      socket.destroy();
      resolve(true);
    });
    socket.once("error", () => resolve(false));
  });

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
