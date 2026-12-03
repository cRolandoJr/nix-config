#!/usr/bin/env python3
"""Show Mako notifications for this session; selecting one removes it from the view."""

import json
import os
from pathlib import Path
import subprocess

runtime = Path(os.environ["XDG_RUNTIME_DIR"]) / "mako-hidden-notifications.json"
pid = subprocess.check_output(
    ["systemctl", "--user", "show", "mako.service", "-p", "MainPID", "--value"], text=True
).strip()
try:
    saved = json.loads(runtime.read_text())
    hidden = set(saved["ids"]) if saved["pid"] == pid else set()
except (FileNotFoundError, ValueError, KeyError):
    hidden = set()

while True:
    active = json.loads(subprocess.check_output(["makoctl", "list", "-j"]))
    history = json.loads(subprocess.check_output(["makoctl", "history", "-j"]))
    active_ids = {item["id"] for item in active}
    entries = list({item["id"]: item for item in active + history}.values())
    entries = [item for item in entries if item["id"] not in hidden]
    if not entries:
        subprocess.run(["rofi", "-e", "No hay notificaciones pendientes de revisar."])
        break

    def clean(value):
        return " ".join((value or "").split())

    lines = [f'{clean(item["app_name"])} · {clean(item["summary"])} — {clean(item["body"])[:160]}' for item in entries]
    choice = subprocess.run(
        ["rofi", "-dmenu", "-i", "-no-custom", "-format", "i", "-p", "Selecciona para quitar",
         "-theme-str", "element alternate.normal { background-color: transparent; }"],
        input="\n".join(lines), text=True, capture_output=True,
    )
    if choice.returncode != 0:
        break
    selected = entries[int(choice.stdout.strip())]["id"]
    if selected in active_ids:
        subprocess.run(["makoctl", "dismiss", "-n", str(selected), "--no-history"], check=True)
    hidden.add(selected)
    runtime.write_text(json.dumps({"pid": pid, "ids": sorted(hidden)}))
