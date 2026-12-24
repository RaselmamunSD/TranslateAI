import { Menu, Tray, nativeImage, type BrowserWindow } from "electron";

export function createSystemTray(
  mainWindow: BrowserWindow,
  actions: {
    onQuit: () => void;
    onPauseResume: () => void;
    onMuteOutgoing: () => void;
    onStopMeeting: () => void;
  },
): Tray {
  // Generate a minimal clean emerald dot icon in-memory so builds work without external .ico assets
  const svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" rx="8" fill="#10b981"/><circle cx="16" cy="16" r="7" fill="#ffffff"/></svg>';
  const icon = nativeImage.createFromDataURL(`data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`);
  const tray = new Tray(icon.resize({ width: 16, height: 16 }));
  tray.setToolTip("LinguaBridge AI — Bangla ↔ English Translator");

  const contextMenu = Menu.buildFromTemplate([
    { label: "Open LinguaBridge AI", click: () => { mainWindow.show(); mainWindow.focus(); } },
    { type: "separator" },
    { label: "Pause / Resume Translation", click: actions.onPauseResume },
    { label: "Mute / Unmute Outgoing English", click: actions.onMuteOutgoing },
    { label: "Stop Active Meeting", click: actions.onStopMeeting },
    { type: "separator" },
    { label: "Quit", click: actions.onQuit },
  ]);

  tray.setContextMenu(contextMenu);
  tray.on("double-click", () => {
    mainWindow.show();
    mainWindow.focus();
  });
  return tray;
}
