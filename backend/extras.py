"""Groups, local transcription and server voice and context-aware recommendations."""

import asyncio, secrets, time, tempfile, shutil, subprocess, os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from .database import *
from .commerce import *


def create_group(uid, name):
    with transaction() as db:
        gid = identifier()
        invite = secrets.token_urlsafe(24)
        g = Group(
            id=gid,
            owner_id=uid,
            name=name[:80] or "Lunch together",
            invite=invite,
            expires=time.time() + 86400,
            members=dump([uid]),
        )
        db.add(g)
        db.add(Cart(id=gid, owner_id=uid, version=0, data=dump({"items": {}})))
        return {"id": gid, "name": g.name, "invite": invite}


def join_group(uid, invite):
    with transaction() as db:
        g = db.scalar(select(Group).where(Group.invite == invite).with_for_update())
        require(
            g is not None and g.expires > time.time(),
            "INVITE",
            "Invitation is invalid or expired.",
        )
        require(
            user_profile(db, uid)["city"].lower()
            == user_profile(db, g.owner_id)["city"].lower(),
            "CITY",
            "Select the group’s city before joining.",
        )
        members = unpack(g, "members")
        if uid not in members:
            require(len(members) < 20, "LIMIT", "Group is full.")
            members.append(uid)
            g.members = dump(members)
            c = lock(db, Cart, g.id)
            c.version += 1
        return {"id": g.id, "name": g.name}


def group_info(uid, gid):
    with transaction() as db:
        c = cart_access(db, uid, gid)
        g = db.get(Group, gid)
        return {
            "id": gid,
            "name": g.name,
            "owner_id": g.owner_id,
            "is_owner": uid == g.owner_id,
            "viewer_id": uid,
            "invite": g.invite if uid == g.owner_id else None,
            "members": [
                {"id": m, "name": user_profile(db, m)["name"]}
                for m in unpack(g, "members")
            ],
            "cart": quote(db, c, False),
        }


def share_line(uid, gid, dish_id, shared):
    with transaction() as db:
        c = cart_access(db, uid, gid)
        data = unpack(c)
        key = uid + ":" + dish_id
        require(
            key in data.get("items", {}), "NOT_FOUND", "Only your items can be changed."
        )
        data["items"][key]["shared"] = bool(shared)
        c.data = dump(data)
        quote(db, c)
        c.version += 1
        return quote(db, c)


def recommendations(uid):
    hour = datetime.now(ZoneInfo("Asia/Kolkata")).hour
    label, query = (
        ("Breakfast", "Breakfast")
        if hour < 11
        else ("Lunch", "")
        if hour < 16
        else ("Evening bites", "Snacks")
        if hour < 19
        else ("Dinner", "")
    )
    results = search(uid, Search(query=query, limit=6))
    if not results["dishes"]:
        results = search(uid, Search(limit=6))
    return {"label": label, "timezone": "Asia/Kolkata", **results}


_whisper_model = None
import threading
_whisper_lock = threading.Lock()


async def transcribe(raw, language="en", content_type="audio/webm"):
    require(not os.getenv("VERCEL"), "VOICE_BROWSER", "Use browser voice input or type your message on the hosted app.")
    require(len(raw) > 100, "AUDIO_EMPTY", "No audio was recorded. Allow microphone access and try again.")
    require(len(raw) <= 12_000_000, "AUDIO_SIZE", "Record speech under 12 MB and try again.")
    mime = content_type.split(";")[0]
    require(mime in ("audio/webm", "audio/mp4", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/ogg"), "AUDIO_FORMAT", "Unsupported recording format. Try another browser.")
    def decode():
        global _whisper_model
        from io import BytesIO
        try:
            from faster_whisper import WhisperModel
            with _whisper_lock:
                if _whisper_model is None:
                    _whisper_model = WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="cpu", compute_type="int8", local_files_only=True)
                segments, _ = _whisper_model.transcribe(BytesIO(raw), language=language, vad_filter=True)
                text = " ".join(part.text for part in segments).strip()
            require(text, "AUDIO_EMPTY", "No speech detected. Record again or type your message.")
            return text
        except RuleError:
            raise
        except Exception as exc:
            raise RuleError("VOICE_LOCAL", "Local transcription could not load or decode audio. Run python3 setup.py to prepare Whisper, then record again.") from exc
    return await asyncio.to_thread(decode)


def speak(text, language="en"):
    require(not os.getenv("VERCEL"), "VOICE_BROWSER", "Use the browser read-aloud button on the hosted app.")
    text = text[:1500]
    command = shutil.which("say") or shutil.which("espeak-ng") or shutil.which("espeak")
    require(
        command is not None,
        "VOICE_OUTPUT",
        "No local speech synthesizer found. macOS includes say; Linux can install espeak.",
    )
    with tempfile.TemporaryDirectory(prefix="twiggy-voice-") as directory:
        path = Path(directory) / (
            "speech.aiff" if Path(command).name == "say" else "speech.wav"
        )
        args = (
            [command, "-o", str(path), "--", text]
            if Path(command).name == "say"
            else [
                command,
                "-v",
                "hi" if language == "hi" else "en",
                "-w",
                str(path),
                "--",
                text,
            ]
        )
        if Path(command).name == "say":
            voices = subprocess.run(
                [command, "-v", "?"], capture_output=True, text=True, timeout=10
            ).stdout.splitlines()
            choices = [
                line.split(" hi_")[0].strip() for line in voices if " hi_" in line
            ]
            if language == "hi":
                require(
                    choices,
                    "VOICE_LANGUAGE",
                    "Install a Hindi system voice in macOS Accessibility → Spoken Content, then retry.",
                )
                args[1:1] = ["-v", choices[0]]
        try:
            subprocess.run(
                args,
                check=True,
                timeout=45,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if path.suffix == ".aiff":
                converter = shutil.which("afconvert")
                require(
                    converter,
                    "VOICE_FORMAT",
                    "macOS afconvert is needed for browser-compatible audio.",
                )
                wav = Path(directory) / "speech.wav"
                subprocess.run(
                    [converter, "-f", "WAVE", "-d", "LEI16", str(path), str(wav)],
                    check=True,
                    timeout=15,
                    capture_output=True,
                )
                path = wav
            data = path.read_bytes()
            require(
                data[:4] == b"RIFF" and data[8:12] == b"WAVE",
                "VOICE_FORMAT",
                "Speech synthesis did not produce playable WAV audio.",
            )
            return data, "audio/wav"
        except (subprocess.SubprocessError, OSError) as exc:
            raise RuleError(
                "VOICE_OUTPUT",
                "Local speech generation failed. Check the installed system voice and retry.",
            ) from exc
