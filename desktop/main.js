const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const http = require("http");

const root = path.resolve(__dirname, "..");
const backendDir = path.join(root, "backend");
const frontendDir = path.join(root, "frontend");
const python = process.env.CREATOROS_PYTHON || "python";
let children = [];
let win;

function waitFor(url, timeoutMs = 90000) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tick = () => {
      http.get(url, (res) => {
        res.resume();
        if (res.statusCode && res.statusCode < 500) return resolve();
        retry();
      }).on("error", retry);
    };
    const retry = () => {
      if (Date.now() - start > timeoutMs) return reject(new Error(`Timed out waiting for ${url}`));
      setTimeout(tick, 1000);
    };
    tick();
  });
}

function startProcess(command, args, cwd) {
  const child = spawn(command, args, { cwd, windowsHide: true, shell: process.platform === "win32" });
  child.on("exit", (code) => {
    if (code && code !== 0 && !app.isQuiting) {
      dialog.showErrorBox("Creator OS service stopped", `${command} exited with code ${code}.`);
    }
  });
  children.push(child);
  return child;
}

async function boot() {
  startProcess(python, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"], backendDir);
  startProcess("npm", ["run", "start", "--", "-p", "3000"], frontendDir);
  await waitFor("http://127.0.0.1:8000/health");
  await waitFor("http://127.0.0.1:3000/dashboard");
}

function createWindow() {
  win = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1024,
    minHeight: 700,
    backgroundColor: "#0e0f12",
    webPreferences: { contextIsolation: true, nodeIntegration: false },
  });
  win.loadURL("http://127.0.0.1:3000/dashboard");
}

app.whenReady().then(async () => {
  try {
    await boot();
    createWindow();
  } catch (err) {
    dialog.showErrorBox("Creator OS could not start", String(err));
    app.quit();
  }
});

app.on("before-quit", () => {
  app.isQuiting = true;
  for (const child of children) {
    try { child.kill(); } catch (_) { /* already stopped */ }
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
