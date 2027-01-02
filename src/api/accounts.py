"""Optional accounts, so someone can keep their mark photos and compare them later.

Everything stays on this computer, in data/app (ignored by git): a small database, and one JPG per photo.
Photos are not encrypted, so anyone who can open this computer's files can see them.
"""
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import time
import zipfile
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints

ROOT = Path(__file__).resolve().parent.parent.parent
FOLDER = Path(os.environ.get("DAWN_DATA") or ROOT / "data" / "app")
COST = 2 ** 15          # work needed to try one password
DAYS = 30               # how long someone stays signed in
MAX_ENTRIES = 500       # per account
MAX_USERS = 100
TRIES, WAIT = 8, 300    # wrong passwords allowed per name, and for how many seconds they count

TABLES = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
    salt BLOB NOT NULL, password BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, expires REAL NOT NULL,
    user INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS entries (id TEXT PRIMARY KEY, user INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mark TEXT NOT NULL, date TEXT NOT NULL, contrast REAL NOT NULL, x REAL, y REAL, radius REAL, photo INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS by_user ON entries(user, date);
"""

Mark = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class SignIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]
    password: str = Field(min_length=8, max_length=200)


class Password(BaseModel):
    password: str = Field(max_length=200)


class OldScore(BaseModel):
    mark: Mark
    date: date
    contrast: float = Field(gt=0, lt=1)


@contextmanager
def database():
    FOLDER.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(FOLDER / "dawn.db", timeout=10)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(TABLES)
        with db:
            yield db
    finally:
        db.close()


def photo_path(entry_id):
    return FOLDER / "photos" / f"{entry_id}.jpg"


def scramble(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=COST, r=8, p=3, maxmem=128 * 1024 * 1024)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


wrong, wrong_lock = {}, Lock()


def check_password(name, password):
    """The user's row, or None. Too many wrong tries for one name are refused for a few minutes."""
    key, now = name.lower(), time.monotonic()
    with wrong_lock:
        for k in [k for k, times in wrong.items() if now - times[-1] > WAIT]:
            del wrong[k]
        recent = [t for t in wrong.get(key, []) if now - t < WAIT]
        if len(recent) >= TRIES:
            raise HTTPException(429, "Too many tries. Please wait a few minutes.")
        wrong[key] = [*recent, now]         # counted first, so tries made at the same time all count
    with database() as db:
        user = db.execute("SELECT * FROM users WHERE name = ?", (name,)).fetchone()
    # the same work is done for a name that does not exist, so timing does not give it away
    made = scramble(password, user["salt"] if user else b"0" * 16)
    if not user or not hmac.compare_digest(made, user["password"]):
        return None
    with wrong_lock:
        wrong.pop(key, None)
    return user


def start_session(db, user_id, request, response):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token_hash(token), time.time() + DAYS * 86400, user_id))
    # scripts cannot read this cookie, and other websites cannot use it
    response.set_cookie("dawn", token, max_age=DAYS * 86400, httponly=True, samesite="strict",
                        secure=request.headers.get("x-forwarded-proto") == "https")


def maybe_user(dawn: Annotated[str | None, Cookie()] = None):
    if not dawn:
        return None
    with database() as db:
        return db.execute("SELECT users.* FROM sessions JOIN users ON users.id = sessions.user "
                          "WHERE token = ? AND expires > ?", (token_hash(dawn), time.time())).fetchone()


def signed_in(user: Annotated[sqlite3.Row | None, Depends(maybe_user)]):
    if not user:
        raise HTTPException(401, "Please sign in first.")
    return user


User = Annotated[sqlite3.Row, Depends(signed_in)]


def as_json(row):
    return {**{k: row[k] for k in ("id", "mark", "date", "contrast", "x", "y", "radius")}, "photo": bool(row["photo"])}


def check_date(day):
    if day > date.today() + timedelta(days=1):      # a day of slack for time zones
        raise HTTPException(422, "That date is in the future.")
    return day.isoformat()


def check_room(db, user, more=1):
    if db.execute("SELECT COUNT(*) FROM entries WHERE user = ?", (user["id"],)).fetchone()[0] + more > MAX_ENTRIES:
        raise HTTPException(409, f"An account can hold {MAX_ENTRIES} scores. Delete some old ones first.")


def routes(open_photo, score):
    """open_photo and score come from main.py: open an upload safely, and measure a mark in it."""
    api = APIRouter(prefix="/api")

    @api.get("/account")
    def who(user: Annotated[sqlite3.Row | None, Depends(maybe_user)]):
        return {"name": user["name"] if user else None}

    @api.post("/account/join")
    def join(body: SignIn, request: Request, response: Response):
        salt = secrets.token_bytes(16)
        made = scramble(body.password, salt)
        with database() as db:
            if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= MAX_USERS:
                raise HTTPException(409, "No more accounts can be made on this computer.")
            try:
                user_id = db.execute("INSERT INTO users (name, salt, password) VALUES (?, ?, ?)",
                                     (body.name, salt, made)).lastrowid
            except sqlite3.IntegrityError as e:
                raise HTTPException(409, "That name is taken. Please choose another.") from e
            start_session(db, user_id, request, response)
        return {"name": body.name}

    @api.post("/account/login")
    def login(body: SignIn, request: Request, response: Response):
        user = check_password(body.name, body.password)
        if not user:
            raise HTTPException(401, "That name and password do not match.")
        with database() as db:
            start_session(db, user["id"], request, response)
        return {"name": user["name"]}

    @api.post("/account/logout")
    def logout(response: Response, dawn: Annotated[str | None, Cookie()] = None):
        with database() as db:
            db.execute("DELETE FROM sessions WHERE token = ?", (token_hash(dawn or ""),))
        response.delete_cookie("dawn")
        return {"name": None}

    @api.post("/account/delete")
    def delete_account(body: Password, user: User, response: Response):
        if not check_password(user["name"], body.password):
            raise HTTPException(403, "That password is not right.")
        with database() as db:
            photos = [r["id"] for r in db.execute("SELECT id FROM entries WHERE user = ?", (user["id"],))]
            db.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        for entry_id in photos:
            photo_path(entry_id).unlink(missing_ok=True)
        response.delete_cookie("dawn")
        return {"name": None}

    @api.get("/account/download")
    def download(user: User):
        """Everything kept for this person: their photos, and their scores in the same form as a browser backup."""
        out = io.BytesIO()
        with database() as db, zipfile.ZipFile(out, "w") as z:
            rows = db.execute("SELECT * FROM entries WHERE user = ? ORDER BY date", (user["id"],)).fetchall()
            names = {r["id"]: f"photos/{r['date']}-{r['id'][:8]}.jpg" for r in rows if r["photo"]}
            z.writestr("dawn-scores.json", json.dumps({"dawn": 1, "scores": [
                {"mark": r["mark"], "date": r["date"], "contrast": r["contrast"], "photo": names.get(r["id"])}
                for r in rows]}, indent=1))
            for entry_id, name in names.items():
                if photo_path(entry_id).exists():
                    z.write(photo_path(entry_id), name)
        return Response(out.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="dawn-photos-and-scores.zip"'})

    @api.get("/entries")
    def entries(user: User):
        with database() as db:
            return [as_json(r) for r in db.execute("SELECT * FROM entries WHERE user = ? ORDER BY date, rowid", (user["id"],))]

    @api.post("/entries")
    def add_entry(user: User, photo: Annotated[UploadFile, File()],
                  x: Annotated[float, Form(ge=0, lt=1)], y: Annotated[float, Form(ge=0, lt=1)],
                  radius: Annotated[float, Form(gt=0, le=0.25)], mark: Annotated[Mark, Form()],
                  day: Annotated[date, Form(alias="date")]):
        when = check_date(day)
        img = open_photo(photo, 2400)
        s = score(img, x, y, radius)
        if s["status"] != "ok":
            raise HTTPException(422, s["reason"])
        entry_id = secrets.token_hex(16)
        path = photo_path(entry_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        img.thumbnail((1600, 1600))
        try:
            with database() as db:
                check_room(db, user)
                db.execute("INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)",
                           (entry_id, user["id"], mark, when, s["contrast"], x, y, radius))
                # a new file made from the pixels only, so location and phone details are dropped
                img.save(path, "JPEG", quality=90, exif=b"")
                row = db.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return as_json(row)

    @api.post("/entries/scores")
    def add_scores(user: User, scores: Annotated[list[OldScore], Field(max_length=MAX_ENTRIES)]):
        """Scores without photos, from this browser or a backup. Ones the account already has are skipped."""
        with database() as db:
            have = {(r["mark"], r["date"], round(r["contrast"], 6)) for r in
                    db.execute("SELECT * FROM entries WHERE user = ?", (user["id"],))}
            new = {(s.mark, check_date(s.date), round(s.contrast, 6)): s for s in scores}
            new = [k for k in new if k not in have]
            check_room(db, user, len(new))
            db.executemany("INSERT INTO entries VALUES (?, ?, ?, ?, ?, NULL, NULL, NULL, 0)",
                           [(secrets.token_hex(16), user["id"], *k) for k in new])
        return {"added": len(new)}

    @api.get("/entries/{entry_id}/photo")
    def entry_photo(entry_id: str, user: User):
        with database() as db:
            row = db.execute("SELECT id FROM entries WHERE id = ? AND user = ? AND photo = 1", (entry_id, user["id"])).fetchone()
        if not row or not photo_path(row["id"]).exists():
            raise HTTPException(404, "That photo was not found.")
        return FileResponse(photo_path(row["id"]), media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

    @api.delete("/entries/{entry_id}")
    def delete_entry(entry_id: str, user: User):
        with database() as db:
            gone = db.execute("DELETE FROM entries WHERE id = ? AND user = ?", (entry_id, user["id"])).rowcount
        if not gone:
            raise HTTPException(404, "That score was not found.")
        photo_path(entry_id).unlink(missing_ok=True)
        return {"deleted": entry_id}

    return api
