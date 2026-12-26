"""Run `python setup.py`; no virtualenv activation or manual run command needed."""

import argparse, getpass, hashlib, json, os, platform, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(args, **kwargs):
    return subprocess.run([str(a) for a in args], cwd=ROOT, check=True, **kwargs)


def ask(text, default=""):
    return (
        input(f"{text}" + (f" [{default}]" if default else "") + ": ").strip()
        or default
    )


def yes(text, default=False):
    return ask(text + " (y/n)", "y" if default else "n").lower() in ["y", "yes"]


def env_bootstrap():
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        found = next(
            (
                shutil.which(n)
                for n in ["python3.13", "python3.12", "python3.11"]
                if shutil.which(n)
            ),
            None,
        )
        if (
            not found
            and platform.system() == "Darwin"
            and shutil.which("brew")
            and sys.stdin.isatty()
            and yes("Install supported Python 3.13 through Homebrew?", True)
        ):
            run(["brew", "install", "python@3.13"])
            prefix = subprocess.check_output(
                ["brew", "--prefix", "python@3.13"], text=True
            ).strip()
            found = str(Path(prefix) / "bin/python3.13")
        if found:
            os.execv(found, [found, str(ROOT / "setup.py"), *sys.argv[1:]])
        raise SystemExit(
            "Install Python 3.11, 3.12 or 3.13, then run this command again. Python 3.15 is not tested with local speech/model packages."
        )
    if PYTHON.exists():
        existing = subprocess.run(
            [
                str(PYTHON),
                "-c",
                'import sys;print(str(sys.version_info.major)+"."+str(sys.version_info.minor))',
            ],
            capture_output=True,
            text=True,
        )
        if existing.returncode or existing.stdout.strip() not in [
            "3.11",
            "3.12",
            "3.13",
        ]:
            backup = ROOT / (".venv.previous-" + str(int(time.time())))
            VENV.rename(backup)
            print("Saved the old unsupported environment as " + backup.name)
    if not PYTHON.exists():
        print("Creating .venv…", flush=True)
        run([sys.executable, "-m", "venv", VENV])
    if Path(sys.prefix).resolve() != VENV.resolve():
        os.execv(str(PYTHON), [str(PYTHON), str(ROOT / "setup.py"), *sys.argv[1:]])


def install():
    req = ROOT / "requirements.txt"
    stamp = VENV / "twiggy-requirements.sha256"
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text() != digest:
        run([PYTHON, "-m", "pip", "install", "-r", req])
        stamp.write_text(digest)


def configure_database(force=False):
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    env = ROOT / ".env"
    if not env.exists():
        shutil.copyfile(ROOT / ".env.example", env)
    if os.name != "nt":
        env.chmod(0o600)
    from backend.database import URL

    url = make_url(URL)
    print("Checking MySQL using backend/database.py…", flush=True)

    def connect(url):
        e = create_engine(
            url,
            connect_args={"connect_timeout": 5}
            if url.drivername.startswith("mysql")
            else {},
        )
        try:
            with e.connect() as c:
                c.execute(text("SELECT 1"))
        finally:
            e.dispose()

    def code(exc):
        return getattr(getattr(exc, "orig", None), "args", [None])[0]

    def check_and_create():
        try:
            connect(url)
        except Exception as exc:
            if code(exc) != 1049:
                raise
            if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", url.database or ""):
                raise SystemExit(
                    "MYSQL_DATABASE must contain only letters, digits and underscores."
                )
            e = create_engine(
                url._replace(database=None), connect_args={"connect_timeout": 5}
            )
            try:
                with e.begin() as c:
                    c.exec_driver_sql(
                        f"CREATE DATABASE IF NOT EXISTS `{url.database}` CHARACTER SET utf8mb4"
                    )
            finally:
                e.dispose()
            connect(url)

    try:
        check_and_create()
        print("MySQL connected. No database questions needed.")
        return
    except Exception as exc:
        error = exc

    # Start only an existing local installation; never install/reinstall MySQL.
    if (
        code(error) in (2002, 2003)
        and platform.system() == "Darwin"
        and url.host in ("localhost", "127.0.0.1")
        and url.port == 3306
    ):
        started = False
        brew = shutil.which("brew")
        if brew:
            installed = subprocess.run(
                [brew, "list", "--formula"], capture_output=True, text=True
            )
            formulas = installed.stdout.splitlines()
            formula = next((f for f in formulas if f == "mysql"), None) or next(
                (f for f in formulas if f.startswith("mysql@")), None
            )
            if formula:
                print(f"Starting installed {formula}…", flush=True)
                started = (
                    subprocess.run([brew, "services", "start", formula]).returncode == 0
                )
        if not started:
            native = Path("/usr/local/mysql/support-files/mysql.server")
            command = shutil.which("mysql.server") or (
                str(native) if native.exists() else None
            )
            if command:
                started = subprocess.run([command, "start"]).returncode == 0
        if started:
            for _ in range(10):
                time.sleep(1)
                try:
                    check_and_create()
                    print("MySQL connected.")
                    return
                except Exception as exc:
                    error = exc
                    if code(error) not in (2002, 2003):
                        break
    if code(error) == 1045:
        raise SystemExit(
            "MySQL rejected the credentials. Set MYSQL_USER and MYSQL_PASSWORD in private .env to your EXISTING MySQL account, then run python setup.py again. Your password is not changed automatically."
        )
    raise SystemExit(
        f"MySQL connection failed (error {code(error)}). Check MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD and MYSQL_DATABASE in .env and make sure your installed server is running."
    )


def frontend():
    npm = shutil.which("npm")
    if (
        not npm
        and platform.system() == "Darwin"
        and shutil.which("brew")
        and sys.stdin.isatty()
        and yes("Install Node.js through Homebrew to build the interface?", True)
    ):
        run(["brew", "install", "node"])
        npm = shutil.which("npm")
    if not npm:
        raise SystemExit(
            "Node.js 22+ is required to build the interface. Install Node.js, then rerun setup."
        )
    package = ROOT / "frontend"
    stamp = package / "node_modules/.twiggy-ready"
    lock = package / "package-lock.json"
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text() != digest:
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=package, check=True)
        stamp.write_text(digest)
    subprocess.run([npm, "run", "build"], cwd=package, check=True)


def ollama():
    from dotenv import dotenv_values, set_key

    values = dotenv_values(ROOT / ".env")
    base = os.getenv("OLLAMA_URL", values.get("OLLAMA_URL", "http://127.0.0.1:11434"))
    command = shutil.which("ollama")
    if not command and platform.system() == "Darwin":
        bundled = Path("/Applications/Ollama.app/Contents/Resources/ollama")
        if bundled.exists():
            command = str(bundled)
        elif shutil.which("brew"):
            run(["brew", "install", "ollama"])
            command = shutil.which("ollama")

    def models():
        with urllib.request.urlopen(base + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.load(r).get("models", [])]

    try:
        available = models()
    except Exception:
        if command:
            if platform.system() == "Darwin":
                opened = subprocess.run(
                    ["open", "-a", "Ollama"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if opened.returncode:
                    subprocess.Popen(
                        [command, "serve"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            else:
                subprocess.Popen(
                    [command, "serve"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            available = []
            for _ in range(10):
                time.sleep(1)
                try:
                    available = models()
                    break
                except Exception:
                    pass
        else:
            available = []
    model = os.getenv("OLLAMA_MODEL", values.get("OLLAMA_MODEL", "qwen3.5:4b"))
    try:
        if model not in available:
            print("Downloading local AI model once:", model, flush=True)
            request = urllib.request.Request(
                base + "/api/pull",
                data=json.dumps({"model": model, "stream": True}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=1800) as response:
                previous = ""
                for line in response:
                    event = json.loads(line)
                    if event.get("error"):
                        raise RuntimeError(event["error"])
                    status = event.get("status", "")
                    if status != previous:
                        print(status, flush=True)
                        previous = status
        print("Loading local AI into memory…", flush=True)
        request = urllib.request.Request(
            base + "/api/generate",
            data=json.dumps(
                {"model": model, "prompt": "", "stream": False, "keep_alive": "30m"}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            json.load(response)
        print("Local AI ready.")
    except Exception as exc:
        print(
            "Ollama could not start/download:",
            str(exc),
            "\nChat will explain the local model error. Manual browsing remains available.",
        )


def voice_setup():
    model = os.getenv("WHISPER_MODEL", "small")
    try:
        from faster_whisper import WhisperModel

        print("Checking local speech model (first run downloads it)…", flush=True)
        try:
            WhisperModel(
                model, device="cpu", compute_type="int8", local_files_only=True
            )
        except Exception:
            WhisperModel(model, device="cpu", compute_type="int8")
        (VENV / "voice-ready").write_text(model) if VENV.exists() else None
        print("Local recording model ready.")
    except Exception as exc:
        print(
            "Speech model unavailable:",
            str(exc),
            "\nRerun setup to retry the download; text chat remains available.",
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--configure-db", action="store_true")
    parser.add_argument("--voice", action="store_true")
    parser.add_argument(
        "--no-models",
        action="store_true",
        help="Skip AI/speech downloads for diagnostic checks",
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    env_bootstrap()
    install()
    configure_database(args.configure_db)
    frontend()
    if not args.no_models:
        ollama()
        voice_setup()
    if args.check:
        print("Setup checks finished.")
        return
    os.execv(
        str(PYTHON),
        [str(PYTHON), str(ROOT / "run.py")],
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except subprocess.CalledProcessError as e:
        raise SystemExit(
            f"Installation/build command failed (exit {e.returncode}). Resolve the error above and rerun setup."
        )
