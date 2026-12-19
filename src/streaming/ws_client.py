"""Persistent WebSocket market data streaming client with automatic reconnection."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
import datetime as dt
import json
import threading
import time
from typing import Any, Callable
from zoneinfo import ZoneInfo

import websockets


NY_TZ = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class MarketTick:
    """Single live market update received from a WebSocket provider."""

    symbol: str
    price: float
    volume: float
    timestamp_utc: dt.datetime
    provider: str

    @property
    def timestamp_ny(self) -> dt.datetime:
        return self.timestamp_utc.astimezone(NY_TZ)


@dataclass
class StreamState:
    """Thread-safe snapshot of the WebSocket stream state."""

    status: str = "DISCONNECTED"
    provider: str = "finnhub"
    symbol: str = "SPY"
    last_error: str | None = None
    last_received_utc: dt.datetime | None = None
    connected_since_utc: dt.datetime | None = None
    reconnect_attempts: int = 0
    total_ticks: int = 0
    ticks: deque[MarketTick] = field(default_factory=lambda: deque(maxlen=2000))


class MarketWebSocketClient:
    """Background persistent WebSocket client for live S&P 500 market updates.

    Supports Finnhub (`wss://ws.finnhub.io?token=...`) and Alpaca IEX
    (`wss://stream.data.alpaca.markets/v2/iex`) without fabricating any ticks.
    """

    def __init__(
        self,
        provider: str = "finnhub",
        symbol: str = "SPY",
        api_key: str = "",
        api_secret: str = "",
        max_ticks: int = 2000,
        base_backoff_sec: float = 2.0,
        max_backoff_sec: float = 60.0,
    ) -> None:
        self.provider = provider.lower().strip()
        self.symbol = symbol.strip()
        self.api_key = api_key.strip()
        self.api_secret = api_secret.strip()
        self.base_backoff_sec = base_backoff_sec
        self.max_backoff_sec = max_backoff_sec

        self._lock = threading.Lock()
        self._state = StreamState(
            status="NO_API_KEY" if not self.api_key else "DISCONNECTED",
            provider=self.provider,
            symbol=self.symbol,
            ticks=deque(maxlen=max_ticks),
        )
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the background WebSocket listener thread if not already running."""
        with self._lock:
            if not self.api_key:
                self._state.status = "NO_API_KEY"
                self._state.last_error = "Clé API WebSocket manquante (aucune donnée simulée)."
                return
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name=f"ws-{self.provider}-{self.symbol}",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        """Signal the background thread to stop and wait briefly."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        with self._lock:
            self._state.status = "DISCONNECTED"

    def snapshot(self) -> dict[str, Any]:
        """Return a thread-safe copy of connection telemetry and buffered ticks."""
        with self._lock:
            ticks_list = list(self._state.ticks)
            return {
                "status": self._state.status,
                "provider": self._state.provider,
                "symbol": self._state.symbol,
                "last_error": self._state.last_error,
                "last_received_utc": self._state.last_received_utc,
                "connected_since_utc": self._state.connected_since_utc,
                "reconnect_attempts": self._state.reconnect_attempts,
                "total_ticks": self._state.total_ticks,
                "ticks": ticks_list,
            }

    def _run_loop(self) -> None:
        asyncio.run(self._consume_forever())

    async def _consume_forever(self) -> None:
        attempt = 0
        while not self._stop_event.is_set():
            try:
                with self._lock:
                    self._state.status = "CONNECTING" if attempt == 0 else "RECONNECTING"
                    self._state.reconnect_attempts = attempt

                await self._connect_and_listen()
                attempt = 0
            except asyncio.CancelledError:
                break
            except Exception as exc:
                attempt += 1
                backoff = min(self.base_backoff_sec * (2 ** min(attempt - 1, 5)), self.max_backoff_sec)
                err_msg = f"{type(exc).__name__}: {exc}"
                if self.api_key:
                    err_msg = err_msg.replace(self.api_key, "***")
                if self.api_secret:
                    err_msg = err_msg.replace(self.api_secret, "***")
                with self._lock:
                    self._state.status = "RECONNECTING"
                    self._state.last_error = err_msg
                    self._state.reconnect_attempts = attempt
                    self._state.connected_since_utc = None

                # Sleep in small increments so stop() responds quickly
                deadline = time.monotonic() + backoff
                while not self._stop_event.is_set() and time.monotonic() < deadline:
                    await asyncio.sleep(0.25)

    async def _connect_and_listen(self) -> None:
        if self.provider == "finnhub":
            url = f"wss://ws.finnhub.io?token={self.api_key}"
            async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                await ws.send(json.dumps({"type": "subscribe", "symbol": self.symbol}))
                self._mark_connected()
                await self._read_messages(ws, self._parse_finnhub)
        elif self.provider == "alpaca":
            url = "wss://stream.data.alpaca.markets/v2/iex"
            async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                await ws.send(json.dumps({
                    "action": "auth",
                    "key": self.api_key,
                    "secret": self.api_secret,
                }))
                await ws.send(json.dumps({
                    "action": "subscribe",
                    "trades": [self.symbol],
                }))
                self._mark_connected()
                await self._read_messages(ws, self._parse_alpaca)
        else:
            raise ValueError(f"Unsupported WebSocket provider: {self.provider}")

    def _mark_connected(self) -> None:
        with self._lock:
            self._state.status = "CONNECTED"
            self._state.last_error = None
            self._state.connected_since_utc = dt.datetime.now(dt.timezone.utc)
            self._state.reconnect_attempts = 0

    async def _read_messages(
        self,
        ws: Any,
        parser: Callable[[str], list[MarketTick]],
    ) -> None:
        while not self._stop_event.is_set():
            try:
                raw_msg = await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            ticks = parser(raw_msg)
            if ticks:
                with self._lock:
                    for tick in ticks:
                        self._state.ticks.append(tick)
                        self._state.last_received_utc = tick.timestamp_utc
                        self._state.total_ticks += 1

    def _parse_finnhub(self, raw_msg: str) -> list[MarketTick]:
        payload = json.loads(raw_msg)
        if payload.get("type") != "trade":
            return []
        out: list[MarketTick] = []
        for item in payload.get("data", []):
            price = item.get("p")
            ts_ms = item.get("t")
            if price is None or ts_ms is None:
                continue
            out.append(
                MarketTick(
                    symbol=str(item.get("s", self.symbol)),
                    price=float(price),
                    volume=float(item.get("v", 0.0)),
                    timestamp_utc=dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc),
                    provider="finnhub",
                )
            )
        return out

    def _parse_alpaca(self, raw_msg: str) -> list[MarketTick]:
        payload = json.loads(raw_msg)
        if not isinstance(payload, list):
            return []
        out: list[MarketTick] = []
        for item in payload:
            if item.get("T") != "t":
                continue
            price = item.get("p")
            ts_str = item.get("t")
            if price is None or ts_str is None:
                continue
            ts_utc = dt.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            out.append(
                MarketTick(
                    symbol=str(item.get("S", self.symbol)),
                    price=float(price),
                    volume=float(item.get("s", 0.0)),
                    timestamp_utc=ts_utc,
                    provider="alpaca",
                )
            )
        return out
