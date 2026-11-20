"""Viestin lähetys vieraalle. Demossa lähetys kirjoitetaan outbox-tiedostoon.

Oikeassa käytössä tähän tulisi esim. Booking.com/Airbnb-viestirajapinta, sähköposti tai SMS.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from .db import now


class Sender(Protocol):
    def send(self, *, message_id: int, to: str, text: str) -> None: ...


class OutboxFileSender:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def send(self, *, message_id: int, to: str, text: str) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": now(), "message_id": message_id, "to": to, "text": text},
                               ensure_ascii=False) + "\n")
