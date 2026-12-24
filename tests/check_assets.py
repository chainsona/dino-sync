#!/usr/bin/env python3
"""Validate the App Store package contract and generated GIF cards."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
REQUIRED = {"id", "name", "version", "author", "summary", "icon", "accent", "category", "permissions"}
ICONS = {"play", "star", "heart", "bell", "gift", "home", "image", "list", "wifi", "shuffle",
         "eye", "edit", "charge", "gps", "settings", "audio", "bulb"}
CATEGORIES = {"games", "tools", "social", "quests", "demos"}
PERMISSIONS = {"led", "wifi", "mesh", "ble", "lamps", "items", "profile", "quest", "http", "rpc"}


def fail(message: str) -> None:
    print(f"FAIL {message}")
    raise SystemExit(1)


def main() -> None:
    manifest = json.loads((APP / "app.json").read_text())
    missing = REQUIRED - set(manifest)
    if missing:
        fail(f"manifest missing {sorted(missing)}")
    if not re.fullmatch(r"[a-z0-9-]{3,24}", manifest["id"]):
        fail("manifest id is not store-compatible")
    if not manifest["name"] or len(manifest["name"]) > 20:
        fail("manifest name is empty or over 20 characters")
    if not re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]):
        fail("manifest version is not semver")
    if not re.fullmatch(r"@[A-Za-z0-9_]+", manifest["author"]):
        fail("manifest author is not an X handle")
    if not manifest["summary"] or len(manifest["summary"]) > 100:
        fail("manifest summary is empty or too long")
    if manifest["icon"] not in ICONS:
        fail("manifest icon is not one of the documented names")
    if manifest["category"] not in CATEGORIES:
        fail("manifest category is not documented")
    if manifest["permissions"] != ["mesh", "led"]:
        fail("the app should ask only for mesh and led")
    if "hosts" in manifest:
        fail("a mesh-only app must not request hosts")
    unknown = set(manifest) - REQUIRED - {"hosts", "files", "filesSize", "temp", "expires", "code"}
    if unknown:
        fail(f"manifest has unknown fields: {sorted(unknown)}")
    if set(manifest["permissions"]) - PERMISSIONS:
        fail("manifest requests an unknown permission")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", manifest["accent"]):
        fail("manifest accent is not a six-digit hex colour")

    main_lua = (APP / "main.lua").read_bytes()
    if len(main_lua) > 64 * 1024:
        fail("main.lua exceeds the 64 KB store limit")

    files = [p for p in APP.rglob("*") if p.is_file() and p.name not in {"main.lua", "app.json"}]
    if len(files) > 64:
        fail(f"too many bundled files: {len(files)}")
    total = sum(p.stat().st_size for p in files)
    if total > 1024 * 1024:
        fail(f"bundled files exceed 1 MB: {total}")
    for path in files:
        rel = path.relative_to(APP).as_posix()
        if len(rel) > 64 or len(path.parts) - len(APP.parts) > 4:
            fail(f"bundle path is too long or deep: {rel}")
        if not re.fullmatch(r"[a-z0-9_.\-/]+", rel) or any(
                part.startswith(".") or part.endswith(".") for part in rel.split("/")):
            fail(f"bundle path breaks the store naming rules: {rel}")
        if path.stat().st_size > 256 * 1024:
            fail(f"file exceeds 256 KB: {rel}")

    main_text = main_lua.decode()
    referenced = re.findall(r'"(art/[^"]+\.gif)"', main_text)
    if len(referenced) != 4 or len(set(referenced)) != 4:
        fail("main.lua should reference four distinct GIFs")
    for rel in referenced:
        if not (APP / rel).is_file():
            fail(f"missing GIF referenced by main.lua: {rel}")
    expected_files = {APP / rel for rel in referenced} | {APP / "lib" / "sync.lua"}
    if set(files) != expected_files:
        fail("the bundle should contain the four GIFs and lib/sync.lua only")

    frame_counts = []
    gif_files = sorted(APP / rel for rel in referenced)
    for path in gif_files:
        image = Image.open(path)
        if image.size != (64, 40):
            fail(f"{path.name} is not 64x40")
        if image.format != "GIF":
            fail(f"{path.name} is not a GIF")
        frames = getattr(image, "n_frames", 1)
        frame_counts.append(frames)
        if frames != 12:
            fail(f"{path.name} should have 12 frames, got {frames}")
        if image.info.get("loop", 0) != 0:
            fail(f"{path.name} should loop forever")
        total_ms = 0
        for i in range(frames):
            image.seek(i)
            total_ms += image.info.get("duration", 0)
        if total_ms != 1320:
            fail(f"{path.name} should play for 1320 ms, got {total_ms}")
    if not all(count == 12 for count in frame_counts):
        fail("all GIFs should have the same frame count")

    print("ok   manifest follows the Solana OS store contract")
    print(f"ok   package: {len(files) + 2} files, {total + len(main_lua) + (APP / 'app.json').stat().st_size} bytes")
    print(f"ok   {len(gif_files)} GIFs: 64x40 @ 3x, 12 frames, 1320 ms loop, {total} bytes")
    print("ok   permissions: mesh, led; hosts: none")
    print("ok   main.lua compiles")


if __name__ == "__main__":
    try:
        subprocess.run(["luac", "-p", str(APP / "main.lua")], check=True)
        for module in (APP / "lib").glob("*.lua"):
            subprocess.run(["luac", "-p", str(module)], check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"FAIL Lua syntax check: {exc}")
        sys.exit(1)
    main()
