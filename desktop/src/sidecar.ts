import { spawn, type ChildProcess } from "child_process";
import * as http from "http";
import * as path from "path";

const DEFAULT_PORT = 8765;
const HEALTH_URL = `http://127.0.0.1:${DEFAULT_PORT}/api/v1/health/live`;

export class BackendSidecar {
  private proc: ChildProcess | null = null;

  private isHealthy(): Promise<boolean> {
    return new Promise((resolve) => {
      const req = http.get(HEALTH_URL, { timeout: 1200 }, (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      });
      req.on("error", () => resolve(false));
      req.on("timeout", () => {
        req.destroy();
        resolve(false);
      });
    });
  }

  async start(isPackaged: boolean): Promise<boolean> {
    // Reuse already-running dev backend if available
    if (await this.isHealthy()) {
      return true;
    }

    const backendDir = isPackaged
      ? path.join(process.resourcesPath, "backend")
      : path.resolve(__dirname, "..", "..", "backend");

    const pythonCmd = process.platform === "win32" ? "python" : "python3";

    this.proc = spawn(
      pythonCmd,
      ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(DEFAULT_PORT)],
      {
        cwd: backendDir,
        env: { ...process.env },
        stdio: ["ignore", "pipe", "pipe"],
        windowsHide: true,
      },
    );

    this.proc.on("error", (err) => {
      console.error("[LinguaBridge Sidecar] Failed to spawn backend:", err.message);
    });

    // Poll up to 20 seconds for backend readiness
    for (let i = 0; i < 40; i++) {
      if (await this.isHealthy()) {
        return true;
      }
      await new Promise((r) => setTimeout(r, 500));
    }
    return false;
  }

  stop(): void {
    if (!this.proc) return;
    try {
      this.proc.kill();
    } catch {
      /* ignore */
    }
    this.proc = null;
  }
}
