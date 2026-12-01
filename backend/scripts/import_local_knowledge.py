# -*- coding: cp1251 -*-
import sys
import json
import re
from pathlib import Path

sys.path.insert(0, "/app")

from sqlmodel import Session
from app.core.db import engine
from app.services.support_service import ingest_local_file

data = json.loads(Path("/tmp/local_knowledge/knowledge_base.json").read_text(encoding="utf-8-sig"))

if isinstance(data, dict):
    data = data.get("items", data.get("documents", []))

print("Записей:", len(data))
success = 0

with Session(engine) as session:
    for i, item in enumerate(data, 1):
        content = item.get("text") or item.get("content") or ""
        if not content.strip():
            print(f"[SKIP] {i}: нет текста")
            continue

        metadata = "\n".join(
            f"{key}: {item.get(key, '')}"
            for key in ("category", "title", "source_title", "url", "heading", "audience", "source_type", "verified_at")
            if item.get(key)
        )
        filename = f"knowledge_{i:03d}.txt"
        try:
            ingest_local_file(session, filename, (metadata + "\n\n" + content).encode("utf-8"))
            success += 1
            print(f"[OK] {i}/{len(data)}")
        except Exception as exc:
            session.rollback()
            print(f"[ERROR] {i}: {exc}")

print(f"Импортировано: {success} из {len(data)}")