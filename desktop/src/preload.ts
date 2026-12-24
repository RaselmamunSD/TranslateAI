import { contextBridge, ipcRenderer } from "electron";

// Secure minimal preload API — NEVER expose Node internals or Gemini API keys here.
contextBridge.exposeInMainWorld("linguabridgeDesktop", {
  platform: process.platform,
  notify: (title: string, body: string) => ipcRenderer.send("desktop:notify", { title, body }),
  setAlwaysOnTop: (flag: boolean) => ipcRenderer.send("desktop:always-on-top", flag),
  minimizeToTray: () => ipcRenderer.send("desktop:minimize-to-tray"),
});
