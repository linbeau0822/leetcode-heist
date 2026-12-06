"""Game rules: rewards, levels, heat, streaks, shop catalogue, and the SQLite store."""
import hashlib
import json
import math
import os
import sqlite3
import threading
import time

DB_PATH = os.environ.get("HEIST_DB", os.path.join(os.path.dirname(__file__), "..", "data", "heist.db"))

REWARDS = {"Easy": (500, 100), "Medium": (1200, 250), "Hard": (3000, 600)}
REMATCH_DAYS = 3
HEAT_DECAY_SECS = 15 * 60
MAX_HEAT = 5

TITLES = [(1, "Street Rat"), (2, "Pickpocket"), (3, "Lookout"), (4, "Wheelman"), (5, "Getaway Driver"),
          (7, "Safecracker"), (10, "Mastermind"), (14, "Crime Boss"), (19, "Kingpin"), (25, "Legend of the City")]

SHOP = [
    # vehicles: speed multiplier on foot is 1.0
    {"id": "car_sedan", "kind": "vehicle", "name": "Rust Bucket Sedan", "price": 1500, "speed": 1.7, "color": "#8a8f98",
     "desc": "It runs. Mostly. Press F to hop in."},
    {"id": "car_muscle", "kind": "vehicle", "name": "Midnight Muscle", "price": 6000, "speed": 2.2, "color": "#e94560",
     "desc": "Loud, fast, impossible to miss."},
    {"id": "car_hyper", "kind": "vehicle", "name": "Neon Hypercar", "price": 20000, "speed": 3.0, "color": "#00f5d4",
     "desc": "For people who solve Hards before breakfast."},
    # outfits (jacket colour)
    {"id": "fit_classic", "kind": "outfit", "name": "Grey Hoodie", "price": 0, "color": "#6c7a89", "desc": "Standard issue."},
    {"id": "fit_red", "kind": "outfit", "name": "Red Leather Jacket", "price": 400, "color": "#ff3860", "desc": "Classic."},
    {"id": "fit_teal", "kind": "outfit", "name": "Teal Tracksuit", "price": 400, "color": "#00d1b2", "desc": "Fresh."},
    {"id": "fit_gold", "kind": "outfit", "name": "Gold Suit", "price": 5000, "color": "#ffd166", "desc": "You've made it."},
    {"id": "fit_violet", "kind": "outfit", "name": "Violet Trenchcoat", "price": 2500, "color": "#b388ff", "desc": "Mysterious."},
    # trails
    {"id": "trail_cyan", "kind": "trail", "name": "Cyan Light Trail", "price": 3000, "color": "#00e5ff", "desc": "Leave a glow behind you."},
    {"id": "trail_magenta", "kind": "trail", "name": "Magenta Light Trail", "price": 3000, "color": "#ff2bd6", "desc": "Synthwave vibes."},
    {"id": "trail_fire", "kind": "trail", "name": "Fire Trail", "price": 9000, "color": "#ff7b00", "desc": "Literally on fire."},
]
SHOP_BY_ID = {s["id"]: s for s in SHOP}


def level_for(xp):
    return int(math.sqrt(max(xp, 0) / 100.0)) + 1


def xp_for_level(level):
    return 100 * (level - 1) ** 2


def title_for(level):
    t = TITLES[0][1]
    for lv, name in TITLES:
        if level >= lv:
            t = name
    return t


class Store:
    def __init__(self, path=DB_PATH):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, created REAL NOT NULL,
            cash INTEGER NOT NULL DEFAULT 0, xp INTEGER NOT NULL DEFAULT 0,
            heat INTEGER NOT NULL DEFAULT 0, heat_at REAL NOT NULL DEFAULT 0,
            items TEXT NOT NULL DEFAULT '["fit_classic"]', state TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS solutions (
            player_id INTEGER, problem_id TEXT, lang TEXT, code TEXT, solved_at REAL, runtime_ms REAL,
            PRIMARY KEY (player_id, problem_id, lang));
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, player_id INTEGER, problem_id TEXT, lang TEXT, at REAL,
            day TEXT, kind TEXT, cash INTEGER, xp INTEGER);
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, player_id INTEGER, problem_id TEXT, lang TEXT, at REAL,
            status TEXT, passed INTEGER, total INTEGER);
        CREATE TABLE IF NOT EXISTS drafts (
            player_id INTEGER, problem_id TEXT, lang TEXT, code TEXT, updated REAL,
            PRIMARY KEY (player_id, problem_id, lang));
        CREATE TABLE IF NOT EXISTS leetcode_accounts (
            player_id INTEGER PRIMARY KEY, session TEXT, csrf TEXT, username TEXT, premium INTEGER,
            auto INTEGER NOT NULL DEFAULT 1, expired INTEGER NOT NULL DEFAULT 0, linked_at REAL);
        CREATE TABLE IF NOT EXISTS lc_sync (
            player_id INTEGER, problem_id TEXT, lang TEXT, status TEXT, message TEXT, submission_id TEXT, at REAL,
            PRIMARY KEY (player_id, problem_id));
        """)
        self.db.commit()

    # ------------------------------------------------------------ players
    def players(self):
        with self.lock:
            rows = self.db.execute("SELECT id, name, xp, cash FROM players ORDER BY id").fetchall()
        return [{"id": r["id"], "name": r["name"], "level": level_for(r["xp"]), "cash": r["cash"]} for r in rows]

    def create_player(self, name):
        name = (name or "").strip()[:24]
        if not name:
            raise ValueError("Pick a name")
        with self.lock:
            try:
                cur = self.db.execute("INSERT INTO players (name, created, cash) VALUES (?, ?, ?)", (name, time.time(), 250))
                self.db.commit()
            except sqlite3.IntegrityError:
                raise ValueError("That name is taken")
            return cur.lastrowid

    def _player(self, pid):
        r = self.db.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()
        if r is None:
            raise KeyError("no such player")
        return r

    def _heat(self, row, now=None):
        now = now or time.time()
        heat = row["heat"]
        if heat > 0 and row["heat_at"]:
            heat = max(0, heat - int((now - row["heat_at"]) // HEAT_DECAY_SECS))
        return heat

    def _set_heat(self, pid, heat, now):
        self.db.execute("UPDATE players SET heat = ?, heat_at = ? WHERE id = ?", (heat, now, pid))

    def streak(self, pid, today):
        days = {r["day"] for r in self.db.execute(
            "SELECT DISTINCT day FROM events WHERE player_id = ? AND day IS NOT NULL", (pid,))}
        if not days:
            return 0, False
        import datetime as dt
        d = dt.date.fromisoformat(today)
        active_today = today in days
        if not active_today:
            d -= dt.timedelta(days=1)
        n = 0
        while d.isoformat() in days:
            n += 1
            d -= dt.timedelta(days=1)
        return n, active_today

    def daily_contract(self, pid, today, problems):
        """Same pick all day: chosen among problems not already solved before today."""
        done = {r[0] for r in self.db.execute(
            "SELECT DISTINCT problem_id FROM events WHERE player_id = ? AND kind = 'first' AND day < ?", (pid, today))}
        problems = [p for p in problems if not p.get("hideUnlessSolved")]
        pool = [p["id"] for p in problems if p["id"] not in done] or [p["id"] for p in problems]
        if not pool:
            return None
        h = int(hashlib.sha256(("%s|%s" % (pid, today)).encode()).hexdigest(), 16)
        return sorted(pool)[h % len(pool)]

    def state(self, pid, today, problems):
        with self.lock:
            row = self._player(pid)
            sols = self.db.execute("SELECT problem_id, lang, code, solved_at, runtime_ms FROM solutions WHERE player_id = ?",
                                   (pid,)).fetchall()
            drafts = self.db.execute("SELECT problem_id, lang, code FROM drafts WHERE player_id = ?", (pid,)).fetchall()
            last = {r["problem_id"]: r["at"] for r in self.db.execute(
                "SELECT problem_id, MAX(at) AS at FROM events WHERE player_id = ? GROUP BY problem_id", (pid,))}
            first = {r["problem_id"]: r["at"] for r in self.db.execute(
                "SELECT problem_id, MIN(at) AS at FROM events WHERE player_id = ? AND kind = 'first' GROUP BY problem_id", (pid,))}
            attempts = {r["problem_id"]: r["n"] for r in self.db.execute(
                "SELECT problem_id, COUNT(*) AS n FROM submissions WHERE player_id = ? GROUP BY problem_id", (pid,))}
            streak, active_today = self.streak(pid, today)
            heat = self._heat(row)
            total_solves = self.db.execute("SELECT COUNT(*) FROM events WHERE player_id = ?", (pid,)).fetchone()[0]
            daily = self.daily_contract(pid, today, problems)
        solved = {}
        now = time.time()
        for s in sols:
            e = solved.setdefault(s["problem_id"], {"langs": {}})
            e["langs"][s["lang"]] = {"code": s["code"], "at": s["solved_at"], "ms": s["runtime_ms"]}
        for p_id, e in solved.items():
            e["first_at"] = first.get(p_id)
            e["last_at"] = last.get(p_id)
            e["rematch"] = bool(last.get(p_id) and now - last[p_id] >= REMATCH_DAYS * 86400)
        dr = {}
        for d in drafts:
            dr.setdefault(d["problem_id"], {})[d["lang"]] = d["code"]
        lvl = level_for(row["xp"])
        return {
            "player": {"id": row["id"], "name": row["name"], "cash": row["cash"], "xp": row["xp"], "level": lvl,
                       "title": title_for(lvl), "level_xp": xp_for_level(lvl), "next_xp": xp_for_level(lvl + 1),
                       "heat": heat, "streak": streak, "active_today": active_today,
                       "items": json.loads(row["items"]), "state": json.loads(row["state"] or "{}"),
                       "total_heists": total_solves},
            "solved": solved, "drafts": dr, "attempts": attempts,
            "daily": daily,
        }

    def save_state(self, pid, state):
        with self.lock:
            self._player(pid)
            self.db.execute("UPDATE players SET state = ? WHERE id = ?", (json.dumps(state)[:20000], pid))
            self.db.commit()

    def save_draft(self, pid, problem_id, lang, code):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO drafts VALUES (?, ?, ?, ?, ?)", (pid, problem_id, lang, code[:200000], time.time()))
            self.db.commit()

    # ------------------------------------------------------------ LeetCode sync
    # lc_sync.status: waiting (not connected yet / session expired), queued, submitting, accepted, rejected (by
    # LeetCode's judge), skipped (Premium), error (gave up after retries)
    def lc_link(self, pid, session, csrf, username, premium):
        with self.lock:
            self._player(pid)
            self.db.execute("INSERT OR REPLACE INTO leetcode_accounts (player_id, session, csrf, username, premium, auto, expired, linked_at) "
                            "VALUES (?, ?, ?, ?, ?, 1, 0, ?)", (pid, session, csrf, username, int(premium), time.time()))
            self.db.commit()

    def lc_update_cookies(self, pid, session, csrf):
        with self.lock:
            self.db.execute("UPDATE leetcode_accounts SET session = ?, csrf = ? WHERE player_id = ?", (session, csrf, pid))
            self.db.commit()

    def lc_unlink(self, pid):
        with self.lock:
            self.db.execute("DELETE FROM leetcode_accounts WHERE player_id = ?", (pid,))
            self.db.execute("UPDATE lc_sync SET status = 'waiting', message = 'Syncs as soon as you connect LeetCode' "
                            "WHERE player_id = ? AND status IN ('queued', 'submitting')", (pid,))
            self.db.commit()

    def lc_mark_expired(self, pid):
        with self.lock:
            self.db.execute("UPDATE leetcode_accounts SET expired = 1 WHERE player_id = ?", (pid,))
            self.db.execute("UPDATE lc_sync SET status = 'waiting', message = 'LeetCode session expired: syncs when you log in again' "
                            "WHERE player_id = ? AND status = 'queued'", (pid,))
            self.db.commit()

    def lc_ready(self, pid):
        with self.lock:
            r = self.db.execute("SELECT expired FROM leetcode_accounts WHERE player_id = ?", (pid,)).fetchone()
        return bool(r) and not r["expired"]

    def lc_active_players(self):
        with self.lock:
            return [r[0] for r in self.db.execute("SELECT player_id FROM leetcode_accounts WHERE expired = 0")]

    def lc_account(self, pid):
        """Includes the secret cookies: only for the sync worker, never send this to the browser."""
        with self.lock:
            r = self.db.execute("SELECT * FROM leetcode_accounts WHERE player_id = ?", (pid,)).fetchone()
        return dict(r) if r else None

    def lc_public(self, pid):
        with self.lock:
            r = self.db.execute("SELECT username, premium, expired FROM leetcode_accounts WHERE player_id = ?", (pid,)).fetchone()
            rows = self.db.execute("SELECT problem_id, lang, status, message, submission_id, at FROM lc_sync WHERE player_id = ?",
                                   (pid,)).fetchall()
        sync = {x["problem_id"]: {"lang": x["lang"], "status": x["status"], "message": x["message"], "at": x["at"],
                                  "submission": x["submission_id"]} for x in rows}
        if not r:
            return {"linked": False, "sync": sync}
        return {"linked": True, "username": r["username"], "premium": bool(r["premium"]), "expired": bool(r["expired"]), "sync": sync}

    def lc_set(self, pid, problem_id, lang, status, message="", submission_id=None, at=None):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO lc_sync VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (pid, problem_id, lang, status, message, submission_id, at or time.time()))
            self.db.commit()

    def lc_next(self):
        with self.lock:
            r = self.db.execute("SELECT player_id, problem_id, lang FROM lc_sync WHERE status = 'queued' AND at <= ? "
                                "ORDER BY at LIMIT 1", (time.time(),)).fetchone()
        return (r["player_id"], r["problem_id"], r["lang"]) if r else None

    def lc_next_due(self):
        """Seconds until the next delayed retry, or None."""
        with self.lock:
            r = self.db.execute("SELECT MIN(at) FROM lc_sync WHERE status = 'queued'").fetchone()[0]
        return None if r is None else max(0.5, r - time.time())

    def lc_requeue_stuck(self):
        """After a restart, anything that was mid-submit goes back in the queue."""
        with self.lock:
            self.db.execute("UPDATE lc_sync SET status = 'queued' WHERE status = 'submitting'")
            self.db.commit()

    def lc_code(self, pid, problem_id, lang):
        with self.lock:
            r = self.db.execute("SELECT code FROM solutions WHERE player_id = ? AND problem_id = ? AND lang = ?",
                                (pid, problem_id, lang)).fetchone()
        return r["code"] if r else None

    def lc_queue_all(self, pid):
        """Queue every cracked vault LeetCode doesn't have yet (newest solution's language), plus anything waiting
        or failed. Accepted, Premium-skipped and judge-rejected ones stay as they are."""
        with self.lock:
            latest = self.db.execute(
                "SELECT s.problem_id, s.lang FROM solutions s WHERE s.player_id = ? AND s.solved_at = "
                "(SELECT MAX(solved_at) FROM solutions t WHERE t.player_id = s.player_id AND t.problem_id = s.problem_id)",
                (pid,)).fetchall()
            have = {r["problem_id"]: r["status"] for r in self.db.execute(
                "SELECT problem_id, status FROM lc_sync WHERE player_id = ?", (pid,))}
            now = time.time()
            for r in latest:
                st = have.get(r["problem_id"])
                if st is None or st in ("waiting", "error"):
                    self.db.execute("INSERT OR REPLACE INTO lc_sync VALUES (?, ?, ?, 'queued', 'Waiting to submit', NULL, ?)",
                                    (pid, r["problem_id"], r["lang"], now))
            self.db.commit()

    def lc_retry(self, pid, problem_id):
        with self.lock:
            self.db.execute("UPDATE lc_sync SET status = 'queued', message = 'Waiting to submit', at = ? "
                            "WHERE player_id = ? AND problem_id = ? AND status IN ('error', 'rejected', 'waiting')",
                            (time.time(), pid, problem_id))
            self.db.commit()

    def buy(self, pid, item_id):
        item = SHOP_BY_ID.get(item_id)
        if not item:
            raise ValueError("Unknown item")
        with self.lock:
            row = self._player(pid)
            items = json.loads(row["items"])
            if item_id in items:
                raise ValueError("You already own that")
            if row["cash"] < item["price"]:
                raise ValueError("Not enough cash")
            items.append(item_id)
            self.db.execute("UPDATE players SET cash = cash - ?, items = ? WHERE id = ?", (item["price"], json.dumps(items), pid))
            self.db.commit()

    def spend(self, pid, amount, what):
        with self.lock:
            row = self._player(pid)
            if row["cash"] < amount:
                raise ValueError("Not enough cash for %s ($%d)" % (what, amount))
            self.db.execute("UPDATE players SET cash = cash - ? WHERE id = ?", (amount, pid))
            self.db.commit()

    # ------------------------------------------------------------ results
    def record(self, pid, problem, lang, code, result, today, problems):
        """Record a graded submission; returns a reward description (or None)."""
        now = time.time()
        pid_ = problem["id"]
        status = result["status"]
        with self.lock:
            row = self._player(pid)
            prev_fail = self.db.execute(
                "SELECT COUNT(*) FROM submissions WHERE player_id = ? AND problem_id = ? AND status != 'accepted' "
                "AND status != 'compile_error' AND at > COALESCE((SELECT MAX(at) FROM events WHERE player_id = ? AND problem_id = ?), 0)",
                (pid, pid_, pid, pid_)).fetchone()[0]
            self.db.execute("INSERT INTO submissions (player_id, problem_id, lang, at, status, passed, total) VALUES (?,?,?,?,?,?,?)",
                            (pid, pid_, lang, now, status, result.get("passed", 0), result.get("total", 0)))
            heat = self._heat(row, now)
            if status != "accepted":
                if status != "compile_error":
                    heat = min(MAX_HEAT, heat + 1)
                    self._set_heat(pid, heat, now)
                self.db.commit()
                return {"heat": heat}

            ms = sum((r.get("ms") or 0) for r in result.get("results", []))
            last_any = self.db.execute("SELECT MAX(at) FROM events WHERE player_id = ? AND problem_id = ?", (pid, pid_)).fetchone()[0]
            had_lang = self.db.execute("SELECT 1 FROM solutions WHERE player_id = ? AND problem_id = ? AND lang = ?",
                                       (pid, pid_, lang)).fetchone()
            daily = self.daily_contract(pid, today, problems)
            self.db.execute("INSERT OR REPLACE INTO solutions VALUES (?, ?, ?, ?, ?, ?)", (pid, pid_, lang, code, now, ms))

            base_cash, base_xp = REWARDS.get(problem.get("difficulty"), REWARDS["Medium"])
            kind, mult, notes = None, 0.0, []
            if last_any is None:
                kind, mult = "first", 1.0
                notes.append("First heist")
            elif now - last_any >= REMATCH_DAYS * 86400:
                kind, mult = "rematch", 0.5
                notes.append("Rematch: still remembered it after %d+ days" % REMATCH_DAYS)
            elif not had_lang:
                kind, mult = "polyglot", 0.25
                notes.append("Polyglot: solved in a new language")
            if kind is None:
                self.db.commit()
                return {"kind": "repeat", "cash": 0, "xp": 0, "notes": ["Already cracked recently - solution saved"],
                        "heat": heat}
            if prev_fail == 0:
                mult *= 1.25
                notes.append("Clean job: no failed submissions (+25%)")
            if daily == pid_ and kind in ("first", "rematch"):
                mult *= 2
                notes.append("Daily contract (x2)")
            cash, xp = int(round(base_cash * mult)), int(round(base_xp * mult))
            old_level = level_for(row["xp"])
            heat = max(0, heat - 2)
            self._set_heat(pid, heat, now)
            self.db.execute("UPDATE players SET cash = cash + ?, xp = xp + ? WHERE id = ?", (cash, xp, pid))
            self.db.execute("INSERT INTO events (player_id, problem_id, lang, at, day, kind, cash, xp) VALUES (?,?,?,?,?,?,?,?)",
                            (pid, pid_, lang, now, today, kind, cash, xp))
            self.db.commit()
            new_level = level_for(row["xp"] + xp)
            return {"kind": kind, "cash": cash, "xp": xp, "notes": notes, "heat": heat,
                    "level_up": new_level if new_level > old_level else None,
                    "title": title_for(new_level) if new_level > old_level else None}
