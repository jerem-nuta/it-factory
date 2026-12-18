"""2.5d: the calls of one reading of a source, such as a Prism Central: a few at a time, each made again when the source is busy.

Jerem, 18 December 21:34: "I think the api doens't return all the objects (vm filter , subnets , storage ..)". A Prism Central with too
many calls answers 429, for IT Factory or for anything else that asks it at that moment; the reading took it as the end of the list.
Now every call of the reading waits, then the call is made again. What still does not answer is said: prism._pages never gives half a
list for the whole one.
"""

import concurrent.futures
import threading
import time

import httpx

AT_ONCE = 4  # calls at the same time, for what is asked one object at a time (the disks of each volume group)
AGAIN = (1, 2, 4, 8, 16)  # seconds before a call is made again
BUSY = (429, 503)  # "too many calls", "not now": everybody waits
SHAKY = (500, 502, 504)  # errors that often pass: asked again twice
LONGEST = 60  # seconds: the most a Retry-After is followed
MOST_WAIT = 600  # seconds of waiting in one reading: beyond it, a refusal is taken as it is
LOST = 3  # calls that never answered, in one reading: beyond them, the source is not there any more
sleep = time.sleep  # tests replace it


def after(headers) -> int:
    """The seconds of a Retry-After header, 0 without one."""
    said = str(headers.get("Retry-After") or "")
    return min(LONGEST, int(said)) if said.isdigit() else 0


class Calls:
    """get(path), or get(path, body), of one reading: (status, JSON). The status is 0 for a call that never answered, when the others do.

    ask(path, body) makes one call. hook(path) is told each one: the steps of a task, or a stop. lists: what each list gave, kept by
    the code that reads them: {address: {"n": objects read, "of": how many the source says it has, "cut": why it stopped before its end}}.
    """

    def __init__(self, ask, hook=None):
        self.ask, self.hook = ask, hook
        self.n = self.again = self.lost = 0
        self.lists: dict[str, dict] = {}
        self._waited, self._until, self._answered, self._lock = 0.0, 0.0, False, threading.Lock()

    def __call__(self, path: str, body=None) -> tuple[int, dict]:
        """One call, made again while the source is busy."""
        for turn, wait in enumerate((*AGAIN, 0)):
            pause = self._until - time.monotonic()
            if pause > 0:
                sleep(pause)
            with self._lock:
                self.n += 1
                if self.hook:
                    self.hook(path)
            try:
                st, ans = self.ask(path, body)
                self._answered = True
            except (httpx.TimeoutException, httpx.RemoteProtocolError, httpx.ReadError):
                self.lost += turn > 1
                if not self._answered or self.lost > LOST:  # it never answered, or it is gone: said at once
                    raise
                st, ans = 0, {}
            said = ans.pop("_after", 0) if isinstance(ans, dict) else 0
            if not wait or self._waited > MOST_WAIT or not (st in BUSY or (turn < 2 and (st in SHAKY or not st))):
                return st, ans
            with self._lock:
                now, self.again = time.monotonic(), self.again + 1
                until = max(self._until, now + (said or wait))
                self._waited += until - max(self._until, now)
                self._until = until
        return st, ans

    def many(self, fn, items) -> list:
        """fn(item) for each item, a few at a time, in the order of the items. What stops one stops the others."""
        items = list(items)
        if len(items) < 2:
            return [fn(x) for x in items]
        with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
            jobs = [pool.submit(fn, x) for x in items]
            try:
                return [j.result() for j in jobs]
            except BaseException:
                for j in jobs:
                    j.cancel()
                raise
