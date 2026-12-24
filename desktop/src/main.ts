import {
  app,
  BrowserWindow,
  globalShortcut,
  ipcMain,
  Notification,
  session,
  type Tray,
} from "electron";
import * as http from "http";
import * as path from "path";
import { BackendSidecar } from "./sidecar";
import { createSystemTray } from "./tray";

const DEV_URL = process.env.VITE_DEV_SERVER_URL || "http://127.0.0.1:5173";
const sidecar = new BackendSidecar();
let mainWindow: BrowserWindow | null = null;
let tray: Tray | null = null;
let isQuitting = false;

function postBackend(apiPath: string): void {
  const req = http.request(
    { hostname: "127.0.0.1", port: 8765, path: apiPath, method: "POST" },
    (res) => res.resume(),
  );
  req.on("error", () => {});
  req.end();
}

function showNotification(title: string, body: string): void {
  if (Notification.isSupported()) {
    new Notification({ title, body }).show();
  }
}

async function createWindow(): Promise<void> {
  mainWindow = new BrowserWindow({
    width: 1320,
    height: 860,
    minWidth: 960,
    minHeight: 640,
    title: "LinguaBridge AI",
    backgroundColor: "#080d0b",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  // Explicit microphone permission handling
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
    const allowed = permission === "media" || permission === "notifications";
    callback(allowed);
  });

  if (app.isPackaged) {
    await mainWindow.loadFile(path.join(__dirname, "..", "..", "frontend", "dist", "index.html"));
  } else {
    await mainWindow.loadURL(DEV_URL);
  }

  mainWindow.on("close", (event) => {
    if (!isQuitting) {
      event.preventDefault();
      mainWindow?.hide();
      showNotification("LinguaBridge AI", "Running in the system tray. Double-click to reopen.");
    }
  });

  tray = createSystemTray(mainWindow, {
    onQuit: () => {
      isQuitting = true;
      app.quit();
    },
    onPauseResume: () => postBackend("/api/v1/meetings/pause"),
    onMuteOutgoing: () => {
      mainWindow?.webContents.send("desktop:toggle-mute-outgoing");
    },
    onStopMeeting: () => postBackend("/api/v1/meetings/stop"),
  });
}

app.whenReady().then(async () => {
  await sidecar.start(app.isPackaged);
  await createWindow();

  globalShortcut.register("CommandOrControl+Shift+L", () => {
    if (!mainWindow) return;
    if (mainWindow.isVisible()) mainWindow.hide();
    else {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  ipcMain.on("desktop:notify", (_e, payload: { title: string; body: string }) => {
    showNotification(payload.title, payload.body);
  });
  ipcMain.on("desktop:always-on-top", (_e, flag: boolean) => {
    mainWindow?.setAlwaysOnTop(Boolean(flag), "floating");
  });
  ipcMain.on("desktop:minimize-to-tray", () => {
    mainWindow?.hide();
  });
});

app.on("before-quit", () => {
  isQuitting = true;
  globalShortcut.unregisterAll();
  sidecar.stop();
  tray?.destroy();
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin" && isQuitting) {
    app.quit();
  }
});
