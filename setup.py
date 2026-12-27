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
            "Install Python 3.11, 3.12 or 3.13, then run this command again. Python 3.15 is not tested with these packages."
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
    env = ROOT / ".env"
    if not env.exists():
        shutil.copyfile(ROOT / ".env.example", env)
        env.chmod(0o600)
        raise SystemExit("Created private .env. Fill in TIDB_HOST, TIDB_PORT, TIDB_USER, TIDB_PASSWORD, TIDB_DATABASE and the AI keys; then rerun python3 setup.py.")
    if os.name != "nt":
        env.chmod(0o600)
    try:
        from backend.database import engine, DATABASE_PROVIDER
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        print(("TiDB Cloud (verified TLS)" if DATABASE_PROVIDER == "tidb" else "MySQL") + " connected.", flush=True)
    except Exception as exc:
        code = getattr(getattr(exc, "orig", None), "args", [None])[0]
        if code == 1049:
            raise SystemExit("Database does not exist. Create the database named in TIDB_DATABASE in TiDB SQL Editor, then rerun setup. Existing MySQL data is not migrated automatically.")
        if code == 1045:
            raise SystemExit("Database authentication failed. Check the full TiDB username and password in private .env.")
        if isinstance(exc, RuntimeError):
            raise SystemExit(str(exc))
        raise SystemExit("Database connection failed. Check private .env, the TiDB public endpoint/port, network access and CA certificate. Credentials are not printed.")
    from backend.agent import provider_status
    for name, status in provider_status().items():
        print(name + ": " + ("credentials configured (not yet live-verified)" if status["configured"] else "credentials missing"))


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
        help="Skip optional speech-model download",
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    env_bootstrap()
    install()
    configure_database(args.configure_db)
    frontend()
    if args.voice and not args.no_models:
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
