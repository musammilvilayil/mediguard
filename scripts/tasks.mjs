// Cross-platform helper behind the npm scripts, so nobody needs `make` on Windows.
import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { startLocal } from "./start_local.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const isWindows = process.platform === "win32";

// The virtual environment lives outside the repo by default: this folder may be
// synced (OneDrive, Dropbox) and thousands of package files slow that down.
const venv = process.env.MEDIGUARD_VENV ?? join(homedir(), ".mediguard", "venv");
const python = join(venv, isWindows ? "Scripts/python.exe" : "bin/python");

function run(command, args, { mayFail = false, ...options } = {}) {
  const result = spawnSync(command, args, { cwd: root, stdio: "inherit", ...options });
  if (result.error) {
    console.error(`Could not run ${command}: ${result.error.message}`);
    process.exit(1);
  }
  if (result.status !== 0 && !mayFail) process.exit(result.status ?? 1);
}

function runPython(args, options) {
  if (!existsSync(python)) {
    console.error(`No Python environment at ${venv}. Run: npm run setup`);
    process.exit(1);
  }
  run(python, args, options);
}

function createEnvFile() {
  const target = join(root, ".env");
  if (existsSync(target)) {
    console.log(".env already exists, leaving it unchanged.");
    return;
  }
  const secrets = ["MYSQL_ROOT_PASSWORD", "MYSQL_MIGRATOR_PASSWORD", "MYSQL_APP_PASSWORD", "JWT_SECRET"];
  let text = readFileSync(join(root, ".env.example"), "utf8");
  for (const name of secrets) {
    text = text.replace(new RegExp(`^${name}=$`, "m"), `${name}=${randomBytes(32).toString("hex")}`);
  }
  writeFileSync(target, text, { mode: 0o600 });
  console.log("Created .env with random secrets.");
}

function choose(names) {
  const name = process.argv[3];
  if (names.includes(name)) return name;
  console.error(`Usage: npm run ${process.argv[2]} -- <${names.join("|")}> [options]`);
  process.exit(1);
}

const tasks = {
  setup() {
    createEnvFile();
    if (!existsSync(python)) run(isWindows ? "python" : "python3", ["-m", "venv", venv]);
    const pip = ["-m", "pip", "install", "--disable-pip-version-check"];
    runPython([...pip, "torch==2.16.0", "torchvision==0.29.2", "--index-url", "https://download.pytorch.org/whl/cpu"]);
    const lists = ["dev", "ai", "train"].flatMap((name) => ["-r", `backend/requirements-${name}.txt`]);
    runPython([...pip, ...lists]);
    // It asks for opencv-python, which clashes with the headless OpenCV used here.
    runPython([...pip, "--no-deps", "ultralytics==8.4.249"]);
    runPython(["scripts/fetch_weights.py"], { mayFail: true });
    // npm is a .cmd file on Windows and cannot be started directly, so run its script with Node.
    run(process.execPath, [process.env.npm_execpath, "--prefix", "frontend", "ci"]);
  },
  local() {
    return startLocal({ root, venv, python, run, createEnvFile, isWindows });
  },
  backend() {
    runPython(
      ["-m", "uvicorn", "app.main:create_app", "--factory", "--reload", "--no-access-log", "--port", process.env.BACKEND_PORT ?? "8010"],
      { cwd: join(root, "backend") },
    );
  },
  test() {
    runPython(["-m", "pytest", "-n", "4", "-m", "not mysql and not real_photos", ...process.argv.slice(3)]);
  },
  "test-photos"() {
    // One at a time: each reading already uses all processor cores.
    runPython(["-m", "pytest", "-v", "tests/test_real_photos.py", ...process.argv.slice(3)]);
  },
  "test-mysql"() {
    runPython(["-m", "pytest", "-m", "mysql", ...process.argv.slice(3)]);
  },
  lint() {
    const code = ["backend", "datasets", "tests", "scripts"];
    runPython(["-m", "ruff", "check", ...code]);
    runPython(["-m", "ruff", "format", "--check", ...code]);
  },
  datasets() {
    runPython([`datasets/${choose(["download", "prepare", "synthesize", "stats"])}.py`, ...process.argv.slice(4)]);
  },
  evaluate() {
    runPython(["scripts/evaluate.py", ...process.argv.slice(3)]);
  },
  samples() {
    runPython(["scripts/check_samples.py", ...process.argv.slice(3)]);
  },
  accept() {
    runPython(["scripts/acceptance.py"]);
  },
  train() {
    runPython([`backend/training/train_${choose(["yolo", "cnn"])}.py`, ...process.argv.slice(4)]);
  },
};

const task = tasks[process.argv[2]];
if (!task) {
  console.error(`Usage: node scripts/tasks.mjs <${Object.keys(tasks).join("|")}>`);
  process.exit(1);
}
task();
