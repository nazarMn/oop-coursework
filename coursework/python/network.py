"""Minimal TCP protocol for networked Player-vs-Player (JSON lines).
Host = car 0, client = car 1. Each side sends {"ax":..,"ay":..} on its turn."""
from __future__ import annotations
import json, socket, threading, queue


class NetPeer:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.inbox: "queue.Queue[dict]" = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()

    @classmethod
    def host(cls, port: int = 5555) -> "NetPeer":
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", port)); srv.listen(1)
        print(f"Waiting for opponent on port {port}...")
        conn, addr = srv.accept(); srv.close()
        print("Connected:", addr)
        return cls(conn)

    @classmethod
    def join(cls, host: str, port: int = 5555) -> "NetPeer":
        return cls(socket.create_connection((host, port)))

    def send(self, msg: dict) -> None:
        self.sock.sendall((json.dumps(msg) + "\n").encode())

    def poll(self) -> dict | None:
        try: return self.inbox.get_nowait()
        except queue.Empty: return None

    def _reader(self) -> None:
        buf = b""
        while True:
            try: chunk = self.sock.recv(4096)
            except OSError: break
            if not chunk: break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self.inbox.put(json.loads(line))
