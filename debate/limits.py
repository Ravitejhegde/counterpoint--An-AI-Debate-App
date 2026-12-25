"""Keeps the app inside the free plans. Every outside call must reserve() here first.

Counts live in a small database, so restarting the app cannot reset them. When the provider reports a
higher count than ours (the same key used elsewhere), the higher one wins.
"""
import datetime as dt
import sqlite3
import threading
import time


class LimitReached(Exception):
    pass


class Limits:
    def __init__(self, path, ai_per_day=50, ai_reserve=2, ai_per_minute=18, search_per_month=1000, search_reserve=50,
                 search_per_day=60, papers_per_day=80, clock=time.time):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("create table if not exists calls(service text, at real, cost integer)")
        self.db.execute("create table if not exists remote(service text, period text, used integer, primary key(service, period))")
        self.db.commit()
        self.lock, self.clock = threading.Lock(), clock
        self.ai_cap, self.ai_total, self.ai_per_minute = ai_per_day - ai_reserve, ai_per_day, ai_per_minute
        self.search_cap, self.search_total, self.search_per_day = search_per_month - search_reserve, search_per_month, search_per_day
        self.papers_cap = papers_per_day  # the research databases give about 100 free searches a day and simply stop after that

    def close(self):
        self.db.close()

    def _now(self):
        return dt.datetime.fromtimestamp(self.clock(), dt.timezone.utc)

    def _since(self, service, start):
        row = self.db.execute("select coalesce(sum(cost),0) from calls where service=? and at>=?", (service, start.timestamp()))
        return row.fetchone()[0]

    def _used(self, service):
        now = self._now()
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start, period = (day, now.strftime("%Y-%m-%d")) if service in ("ai", "papers") else (day.replace(day=1), now.strftime("%Y-%m"))
        remote = self.db.execute("select used from remote where service=? and period=?", (service, period)).fetchone()
        return max(self._since(service, start), remote[0] if remote else 0), period, day

    def reserve(self, service, cost=1):
        """Count a call before it is made. Failed calls stay counted, because the provider may count them too."""
        with self.lock:
            used, period, day = self._used(service)
            if service == "ai":
                if used + cost > self.ai_cap:
                    raise LimitReached("Today's free AI requests are used up. They reset at midnight UTC.")
                if self._since("ai", dt.datetime.fromtimestamp(self.clock() - 60, dt.timezone.utc)) + cost > self.ai_per_minute:
                    raise LimitReached("Too many AI requests this minute.")
            elif service == "papers":
                if used + cost > self.papers_cap:
                    raise LimitReached("Today's free searches of research papers are used up.")
            else:
                if used + cost > self.search_cap:
                    raise LimitReached("This month's free searches are used up.")
                if self._since("search", day) + cost > self.search_per_day:
                    raise LimitReached("Today's share of the free searches is used up.")
            try:
                self.db.execute("insert into calls values(?,?,?)", (service, self.clock(), cost))
                # Keep a provider count that is ahead of ours moving, so later calls add to it.
                self.db.execute("update remote set used=used+? where service=? and period=?", (cost, service, period))
                self.db.commit()
            except sqlite3.Error as e:  # the folder is full, locked or gone: what cannot be counted is not sent
                raise LimitReached("The free requests cannot be counted, because the app cannot write to its data folder.") from e

    def sync(self, service, used):
        """Raise our count to the provider's. Never lowers it, because provider counts lag behind."""
        with self.lock:
            _, period, _ = self._used(service)
            self.db.execute("insert into remote values(?,?,?) on conflict(service,period) do update set used=max(used,excluded.used)",
                            (service, period, int(used)))
            self.db.commit()

    def left(self, service):
        with self.lock:
            used, _, day = self._used(service)
            if service == "ai":
                return max(0, self.ai_cap - used)
            if service == "papers":
                return max(0, self.papers_cap - used)
            return max(0, min(self.search_cap - used, self.search_per_day - self._since("search", day)))

    def report(self):
        with self.lock:
            ai, search = self._used("ai")[0], self._used("search")[0]
        return {"ai": {"used": ai, "stop_at": self.ai_cap, "limit": self.ai_total, "period": "today"},
                "search": {"used": search, "stop_at": self.search_cap, "limit": self.search_total, "period": "this month"}}
