"""W6 item 10: one spare audio helper kept started while the line is idle (flag ``spare_helper``). The next open takes it without
``start()``; a spare that died or is older than ``max_age_s`` is not taken (it is closed off the path) and the open goes the usual way.
Cause: offer_ms 5-11 s after a pause against 1.2 s warm (controlled_host.open_subscription, the helper start is in offer_ms).
U31: a spare nobody takes is renewed by the idle line itself, at RENEW_AT of ``max_age_s``: ``take`` refused one older than that, so the first open after a long idle (U31: ready at 15 s
against 1.8 s for the second) found none and paid the helper start; the next call's ``ensure`` came only at the end of a call."""
import asyncio
import time


def alive(bridge):
    """A started helper whose process has not exited and that nobody closed."""
    if bridge is None or getattr(bridge,'_closed',False) or getattr(bridge,'closed',False) is True:return False
    try:process=bridge.process
    except Exception:return False
    return process is not None and getattr(process,'returncode',None) is None


RENEW_AT=0.5      # of ``max_age_s``: an idle spare is replaced by a started one at this age


class SpareHelper:
    def __init__(self,factory,*,max_age_s=1800,clock=time.monotonic,sleep=asyncio.sleep):
        self.factory,self.max_age_s,self.clock,self._sleep=factory,max_age_s,clock,sleep
        self.bridge=None;self.born=None;self._starting=None;self._keeper=None

    def _fresh(self):
        return self.bridge is not None and alive(self.bridge) and self.clock()-self.born<=self.max_age_s

    def ensure_later(self):
        """E92: ask for a started helper as the call arrives (the first call of the process, or after a restart), without waiting for it.
        The open that follows joins the start already under way (``join_spare_start``) instead of starting a second helper. A start already
        under way, or a live spare, is not asked for again. Errors stay here: no spare is no harm."""
        if self._fresh() or self._starting is not None:return
        self._starting=asyncio.ensure_future(self._start())
        self._starting.add_done_callback(lambda _:None)

    async def ensure(self):
        """A live spare is there after this (one start at a time); a stale one is closed first. Errors stay here: no spare is no harm."""
        if self._fresh():self._watch();return self.bridge
        if self._starting is not None:return await self._starting
        stale,self.bridge=self.bridge,None
        if stale is not None:await _close(stale)
        self._starting=asyncio.ensure_future(self._start())
        try:return await self._starting
        finally:
            self._starting=None
            if self.bridge is not None:self._watch()

    async def _start(self):
        bridge=self.factory()
        try:await bridge.start()
        except Exception:
            await _close(bridge);return None
        self.bridge,self.born=bridge,self.clock();return bridge

    def _watch(self):
        """U31: one keeper per pool while a spare waits (a task of the loop that runs the calls, like the ``ensure`` at the end of a call)."""
        if self._keeper is None or self._keeper.done():
            try:self._keeper=asyncio.get_running_loop().create_task(self._keep())
            except RuntimeError:pass

    async def _keep(self):
        """Sleeps until the waiting spare is RENEW_AT of its age limit old, then replaces it; ends when nothing waits (taken: the call's end makes the next one)."""
        while self.bridge is not None:
            wait=self.born+self.max_age_s*RENEW_AT-self.clock()
            if wait>0:
                await self._sleep(wait);continue
            if await self._renew() is None:return

    async def _renew(self):
        stale,self.bridge=self.bridge,None
        if stale is not None:await _close(stale)
        if self._starting is not None:return await self._starting
        self._starting=asyncio.ensure_future(self._start())
        try:return await self._starting
        finally:self._starting=None

    def take(self):
        """The live spare (it is no longer kept), or None: none, dead or too old (that one is closed in the background)."""
        bridge,self.bridge=self.bridge,None
        if bridge is None:return None
        if alive(bridge) and self.clock()-self.born<=self.max_age_s:return bridge
        try:asyncio.get_running_loop().create_task(_close(bridge))
        except RuntimeError:pass
        return None

    async def close(self):
        keeper,self._keeper=self._keeper,None
        if keeper is not None and keeper is not asyncio.current_task():keeper.cancel()
        bridge,self.bridge=self.bridge,None
        if bridge is not None:await _close(bridge)


async def _close(bridge):
    try:await bridge.close()
    except Exception:pass
