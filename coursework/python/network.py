"""Minimal TCP protocol for networked Player-vs-Player (JSON lines).
Host = car 0, client = car 1. Each side sends {"ax": int, "ay": int} on its turn."""
from __future__ import annotations

import json
import queue
import socket
import threading


class NetPeer:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.inbox: queue.Queue[dict] = queue.Queue()
        self.connected = True
        self.error: str | None = None
        self._closed = False
        self._send_lock = threading.Lock()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    @classmethod
    def host(cls, port: int = 5555, timeout: float | None = None) -> "NetPeer":
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind(("0.0.0.0", port))
            srv.listen(1)
            srv.settimeout(timeout)
            print(f"Waiting for opponent on port {port}...")
            conn, addr = srv.accept()
            conn.settimeout(None)
            print("Connected:", addr)
            return cls(conn)
        finally:
            srv.close()

    @classmethod
    def join(cls, host: str, port: int = 5555, timeout: float = 10.0) -> "NetPeer":
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.settimeout(None)
        return cls(sock)

    def send(self, msg: dict) -> bool:
        if not self.connected or self._closed:
            return False
        payload = (json.dumps(msg) + "\n").encode("utf-8")
        try:
            with self._send_lock:
                self.sock.sendall(payload)
            return True
        except OSError as exc:
            self.error = str(exc)
            self.connected = False
            return False

    def poll(self) -> dict | None:
        try:
            return self.inbox.get_nowait()
        except queue.Empty:
            return None

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.connected = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

    def _reader(self) -> None:
        buf = b""
        try:
            while not self._closed:
                chunk = self.sock.recv(4096)
                if not chunk:
                    if not self._closed:
                        self.error = self.error or "Opponent disconnected"
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        msg = json.loads(line.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        self.error = f"Invalid network message: {exc}"
                        continue
                    if isinstance(msg, dict):
                        self.inbox.put(msg)
        except OSError as exc:
            if not self._closed:
                self.error = str(exc)
        finally:
            self.connected = False
