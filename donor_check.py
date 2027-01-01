# SPDX-License-Identifier: GPL-2.0-only
"""Read-only inventory of literal vendor interface references in extracted Android userspace."""
import argparse
import json
import os
from pathlib import Path
import re
import stat

PARTITIONS = ("system", "system_ext", "product", "vendor", "odm",
              "my_product", "my_company", "my_bigball", "my_manifest", "my_region")
KNOWN = {
    "/proc/oplus_frame_boost/ctrl": "partial frame hint support",
    "/proc/oplus_frame_boost/sys_ctrl": "partial group assignment support",
    "/proc/shell-temp": "temperature telemetry",
    "/sys/touchpanel/oplus_gesture_mode": "board gesture interface",
    "oplus_hans": "Hans generic netlink",
}
REF = re.compile(rb"/(?:proc|sys|dev)/[A-Za-z0-9._/+:-]{1,384}|(?<!\w)oplus_hans(?!\w)")
FLAGS = re.compile(rb"oplus|oneplus|oppo|frame_boost|sched_assist|shell-temp|"
                   rb"touchpanel|walt|hmbird|horae|uad_ctrl|ux_task|game_opt", re.I)
PROP = re.compile(rb"^(ro\.(?:build\.version\.(?:sdk|release)|build\.display\.id|"
                  rb"product\.(?:system\.)?model|build\.version\.oplusrom))=([^\r\n]{1,180})", re.M)


def link(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def references(stream):
    tail = b""
    found = set()
    while True:
        chunk = stream.read(1024 * 1024)
        buf = tail + chunk
        for match in REF.finditer(buf):
            ref = match.group()
            if chunk and match.end() == len(buf):
                continue
            if ref == b"oplus_hans" or FLAGS.search(ref):
                found.add(ref.decode())
        if not chunk:
            return found
        tail = buf[-512:]


def scan(root):
    hits, props, errors, partitions = {}, {}, [], []
    count = 0

    def error(exc):
        errors.append(str(exc))

    for name in PARTITIONS:
        base = root / name
        if not base.is_dir() or link(base):
            continue
        partitions.append(name)
        for directory, dirs, files in os.walk(base, onerror=error):
            here = Path(directory)
            dirs[:] = sorted(d for d in dirs if d != "modules" and not link(here / d))
            for filename in sorted(files):
                path = here / filename
                if path.suffix.lower() in (".img", ".ko", ".dtb", ".dtbo", ".zip", ".bin"):
                    continue
                try:
                    if link(path) or not path.is_file():
                        continue
                    rel = path.relative_to(root).as_posix()
                    with path.open("rb") as stream:
                        magic = stream.read(4)
                        if filename == "build.prop":
                            stream.seek(0)
                            props[rel] = {k.decode(): v.decode(errors="replace") for k, v in
                                          PROP.findall(stream.read(1024 * 1024))}
                        if magic != b"\x7fELF" and path.suffix not in (
                                ".rc", ".xml", ".sh", ".prop", ".conf", ".json", ".dex"):
                            continue
                        count += 1
                        stream.seek(0)
                        for ref in sorted(references(stream)):
                            hits.setdefault(ref, []).append(rel)
                except OSError as exc:
                    error(exc)
    if not count:
        raise ValueError("No readable userspace files in extracted partition directories.")
    return {"partitions": partitions, "scanned_files": count, "properties": props,
            "references": {ref: {"review": KNOWN.get(ref, "unverified"), "files": paths}
                           for ref, paths in sorted(hits.items())}, "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory containing system/, product/, etc.")
    try:
        report = scan(parser.parse_args().root)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["errors"])))
