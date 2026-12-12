"""Run both local services and shut down only the processes this launcher owns."""

import argparse
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def port_available(port):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def wait_ready(url, process, seconds=35):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return True
        except httpx.RequestError:
            pass
        time.sleep(0.25)
    return False


def main():
    parser = argparse.ArgumentParser(description="Start CampusStay locally")
    parser.add_argument("--demo", action="store_true", help="Seed fictional data and enable demo account shortcuts")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    args = parser.parse_args()
    if not all(1 <= port <= 65535 for port in [args.api_port, args.ui_port]) or args.api_port == args.ui_port:
        parser.error("Choose two distinct ports between 1 and 65535")
    for port in [args.api_port, args.ui_port]:
        if not port_available(port):
            print(f"Port {port} is already in use. Close the other app or choose --api-port / --ui-port.")
            return 1

    from backend.config import settings
    from backend.database import make_engine
    from backend.seed import seed_demo

    config = settings()
    if args.demo:
        engine = make_engine(config["database_url"])
        seed_demo(engine)
        engine.dispose()
    env = os.environ.copy()
    env["DEMO_MODE"] = "1" if args.demo else "0"
    env["API_URL"] = f"http://127.0.0.1:{args.api_port}"
    env["PYTHONUTF8"] = "1"
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    processes = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        with (logs / "api.log").open("w", encoding="utf-8") as api_log, (logs / "streamlit.log").open("w", encoding="utf-8") as ui_log:
            backend = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(args.api_port)],
                cwd=ROOT,
                env=env,
                stdout=api_log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            processes.append(backend)
            if not wait_ready(f"{env['API_URL']}/health", backend):
                print("Backend didn't start. See logs/api.log.")
                return 1
            frontend = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "streamlit",
                    "run",
                    "streamlit_app.py",
                    "--server.address=127.0.0.1",
                    f"--server.port={args.ui_port}",
                    "--server.headless=true",
                    "--browser.gatherUsageStats=false",
                ],
                cwd=ROOT,
                env=env,
                stdout=ui_log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            processes.append(frontend)
            ui_url = f"http://127.0.0.1:{args.ui_port}"
            if not wait_ready(f"{ui_url}/_stcore/health", frontend):
                print("Frontend didn't start. See logs/streamlit.log.")
                return 1
            print(f"CampusStay: {ui_url}\nAPI docs:   {env['API_URL']}/docs\nPress Ctrl+C to stop both services.", flush=True)
            if args.demo:
                print("Demo accounts: student@example.com | owner@example.com | admin@example.com\nDemo password: CampusDemo!2026", flush=True)
            if not args.no_browser:
                webbrowser.open(ui_url)
            while all(process.poll() is None for process in processes):
                time.sleep(0.5)
            print("A service stopped. Check logs/api.log and logs/streamlit.log.")
            return 1
    except KeyboardInterrupt:
        print("\nStopping CampusStay.")
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
