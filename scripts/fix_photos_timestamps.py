#!/usr/bin/env python3
"""Copy Google Photos Takeout media and apply dates from JSON sidecars.

Read-only on --source. All writes go under --output. Default is a dry run.
Prefers photoTakenTime (capture) over creationTime (often upload time).

Requires Python 3.9+. ExifTool is optional but needed to embed EXIF/GPS
in the copies; without it, only filesystem modification times are set.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


MEDIA_EXT = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".heic",
    ".heif",
    ".tif",
    ".tiff",
    ".bmp",
    ".cr2",
    ".cr3",
    ".nef",
    ".arw",
    ".dng",
    ".raf",
    ".orf",
    ".rw2",
    ".mp4",
    ".mov",
    ".m4v",
    ".avi",
    ".mkv",
    ".3gp",
    ".mpg",
    ".mpeg",
    ".webm",
}

# Newer Takeout sidecars end with this phrase, sometimes truncated by length limits.
SUPPLEMENTAL_RE = re.compile(
    r"\.supplemental-meta(?:data)?$",
    re.IGNORECASE,
)
SWAPPED_DUP_RE = re.compile(
    r"^(?P<stem>.*)(?P<ext>\.[^.]+)(?P<dup>\(\d+\))$"
)
JSON_DUP_ON_EXT_RE = re.compile(
    r"^(?P<stem>.*)(?P<dup>\(\d+\))(?P<ext>\.[^.]+)$"
)


def paths_overlap(path_a: Path | str, path_b: Path | str) -> bool:
    """True if real paths are equal or one contains the other.

    Both paths are resolved with os.path.realpath (symlinks followed)
    before os.path.commonpath is used.
    """
    real_a = os.path.realpath(path_a)
    real_b = os.path.realpath(path_b)
    try:
        common = os.path.commonpath([real_a, real_b])
    except ValueError:
        # Different drives or otherwise no common prefix.
        return False
    return common == real_a or common == real_b


def overlap_error(output: Path | str, other: Path | str, other_label: str) -> str:
    return (
        f"--output {os.path.realpath(output)!r} overlaps {other_label} "
        f"{os.path.realpath(other)!r}: they are the same path, or one is "
        f"inside the other. Choose an output directory that is not inside "
        f"an input path and does not contain one."
    )



def is_media(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in MEDIA_EXT


def load_json(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8-sig")
        data = json.loads(text)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def unix_to_dt(timestamp: str | int | float) -> datetime | None:
    try:
        value = float(timestamp)
    except (TypeError, ValueError):
        return None
    # Takeout uses Unix seconds; ignore obviously broken values.
    if value < 0 or value > 4102444800:  # 2100-01-01
        return None
    return datetime.fromtimestamp(value, tz=timezone.utc)


def taken_time(data: dict) -> datetime | None:
    block = data.get("photoTakenTime") or {}
    if isinstance(block, dict):
        dt = unix_to_dt(block.get("timestamp"))
        if dt:
            return dt
    return None


def creation_time(data: dict) -> datetime | None:
    block = data.get("creationTime") or {}
    if isinstance(block, dict):
        return unix_to_dt(block.get("timestamp"))
    return None


def geo_from(data: dict) -> tuple[float, float, float | None] | None:
    for key in ("geoDataExif", "geoData"):
        block = data.get(key)
        if not isinstance(block, dict):
            continue
        try:
            lat = float(block.get("latitude") or 0)
            lon = float(block.get("longitude") or 0)
        except (TypeError, ValueError):
            continue
        if lat == 0 and lon == 0:
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        alt = block.get("altitude")
        try:
            altitude = float(alt) if alt is not None else None
        except (TypeError, ValueError):
            altitude = None
        return lat, lon, altitude
    return None


def sidecar_candidates(json_path: Path) -> list[str]:
    """Possible media filenames (not paths) for a sidecar."""
    name = json_path.name
    if name.lower().endswith(".json"):
        name = name[:-5]
    # Strip .supplemental-metadata and truncated variants.
    lowered = name.lower()
    idx = lowered.rfind(".supplemental-meta")
    if idx != -1:
        name = name[:idx]

    candidates = [name]

    # photo.jpg(1) -> photo(1).jpg  (common Takeout mismatch)
    match = SWAPPED_DUP_RE.match(name)
    if match:
        candidates.append(
            match.group("stem") + match.group("dup") + match.group("ext")
        )
    # photo(1).jpg already — also try photo.jpg
    match = JSON_DUP_ON_EXT_RE.match(name)
    if match:
        candidates.append(match.group("stem") + match.group("ext"))
        candidates.append(
            match.group("stem") + match.group("ext") + match.group("dup")
        )
    # Deduplicate while preserving order
    seen = set()
    out = []
    for item in candidates:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def resolve_under(directory: Path, filename: str) -> Path | None:
    direct = directory / filename
    if direct.is_file():
        return direct
    # Case-insensitive fallback in the same folder only
    target = filename.lower()
    try:
        for child in directory.iterdir():
            if child.is_file() and child.name.lower() == target:
                return child
    except OSError:
        return None
    return None


def find_media_for_sidecar(json_path: Path, data: dict) -> Path | None:
    directory = json_path.parent
    for filename in sidecar_candidates(json_path):
        found = resolve_under(directory, filename)
        if found and is_media(found):
            return found
    title = data.get("title")
    if isinstance(title, str) and title:
        found = resolve_under(directory, title)
        if found and is_media(found):
            return found
        # Title sometimes lacks a duplicate suffix that the file has
        stem = Path(title).stem
        ext = Path(title).suffix
        if ext:
            for child in sorted(directory.glob(f"{stem}*{ext}")):
                if is_media(child):
                    return child
    return None


def exiftool_available() -> bool:
    return shutil.which("exiftool") is not None


def dt_exif(dt: datetime) -> str:
    return dt.strftime("%Y:%m:%d %H:%M:%S")


def apply_exiftool(path: Path, dt: datetime, geo: tuple[float, float, float | None] | None) -> str | None:
    cmd = [
        "exiftool",
        "-overwrite_original",
        "-charset",
        "utf8",
        f"-DateTimeOriginal={dt_exif(dt)}",
        f"-CreateDate={dt_exif(dt)}",
        f"-ModifyDate={dt_exif(dt)}",
        f"-FileModifyDate={dt_exif(dt)}",
        "-Keys:CreationDate=" + dt.strftime("%Y-%m-%dT%H:%M:%S"),
    ]
    if geo:
        lat, lon, alt = geo
        lat_ref = "N" if lat >= 0 else "S"
        lon_ref = "E" if lon >= 0 else "W"
        cmd.extend(
            [
                f"-GPSLatitude={abs(lat)}",
                f"-GPSLatitudeRef={lat_ref}",
                f"-GPSLongitude={abs(lon)}",
                f"-GPSLongitudeRef={lon_ref}",
            ]
        )
        if alt is not None:
            cmd.append(f"-GPSAltitude={alt}")
            cmd.append(f"-GPSAltitudeRef={'0' if alt >= 0 else '1'}")
    cmd.append(str(path))
    try:
        result = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        return str(exc)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "exiftool failed").strip()
        return err
    return None


def safe_output_path(source_root: Path, output_root: Path, source_file: Path) -> Path:
    try:
        rel = source_file.resolve().relative_to(source_root.resolve())
    except ValueError:
        rel = Path(source_file.name)
    dest = (output_root / rel).resolve()
    if output_root.resolve() not in dest.parents and dest != output_root.resolve():
        raise ValueError(f"Refusing to write outside --output: {dest}")
    return dest


def collect_pairs(source_root: Path) -> tuple[list[dict], list[Path]]:
    """Return (matches, unmatched_json)."""
    json_files = sorted(
        p for p in source_root.rglob("*.json") if p.is_file()
    )
    matches = []
    unmatched = []
    claimed: set[Path] = set()
    for json_path in json_files:
        data = load_json(json_path)
        if not data:
            unmatched.append(json_path)
            continue
        # Skip JSON that does not look like a Photos sidecar (e.g. Drive metadata).
        title = data.get("title")
        looks_sidecar = (
            "supplemental-meta" in json_path.name.lower()
            or isinstance(data.get("photoTakenTime"), dict)
            or (isinstance(title, str) and Path(title).suffix.lower() in MEDIA_EXT)
        )
        if not looks_sidecar:
            continue
        media = find_media_for_sidecar(json_path, data)
        if not media:
            unmatched.append(json_path)
            continue
        resolved = media.resolve()
        dt = taken_time(data) or creation_time(data)
        record = {
            "json": json_path,
            "media": media,
            "taken": taken_time(data),
            "creation": creation_time(data),
            "used": dt,
            "used_source": "photoTakenTime"
            if taken_time(data)
            else ("creationTime" if creation_time(data) else None),
            "geo": geo_from(data),
            "title": title if isinstance(title, str) else None,
        }
        if resolved in claimed:
            # Prefer a sidecar that has photoTakenTime over one that only has creationTime.
            existing = next(m for m in matches if m["media"].resolve() == resolved)
            if existing["used_source"] != "photoTakenTime" and record["used_source"] == "photoTakenTime":
                matches[matches.index(existing)] = record
            continue
        claimed.add(resolved)
        matches.append(record)
    return matches, unmatched


def media_without_sidecar(source_root: Path, matches: list[dict]) -> list[Path]:
    matched = {item["media"].resolve() for item in matches}
    orphan = []
    for path in sorted(source_root.rglob("*")):
        if is_media(path) and path.resolve() not in matched:
            orphan.append(path)
    return orphan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Copy Takeout photos/videos and apply JSON sidecar dates to the copies only."
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Extracted Takeout folder (or a Google Photos folder inside it)",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="New directory for copies and a mapping report (must not overlap --source)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually copy and tag. Default is a dry run.",
    )
    parser.add_argument(
        "--copy-unmatched-media",
        action="store_true",
        help="Also copy media files that have no matching JSON (no date changes unless EXIF already exists)",
    )
    parser.add_argument(
        "--no-exiftool",
        action="store_true",
        help="Do not call exiftool; only set filesystem modification times on copies",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    source = Path(args.source)
    output = Path(args.output)
    if not source.is_dir():
        print(f"--source is not a directory: {source}", file=sys.stderr)
        return 2
    if paths_overlap(source, output):
        print(overlap_error(output, source, "--source"), file=sys.stderr)
        return 2

    use_exif = (not args.no_exiftool) and exiftool_available()
    if args.apply and not args.no_exiftool and not use_exif:
        print(
            "exiftool not found on PATH. Copies will get filesystem dates only. "
            "Install ExifTool (https://exiftool.org/) for embedded EXIF/GPS, or pass --no-exiftool to silence this.",
            file=sys.stderr,
        )

    matches, unmatched_json = collect_pairs(source)
    orphans = media_without_sidecar(source, matches)

    lines = [
        "Google Photos Takeout timestamp mapping",
        f"Source: {source.resolve()}",
        f"Output: {output.resolve()}",
        f"Mode: {'APPLY' if args.apply else 'DRY RUN (no copies written)'}",
        f"exiftool: {'yes' if use_exif else 'no'}",
        f"Matched media+JSON: {len(matches)}",
        f"JSON sidecars not matched to media: {len(unmatched_json)}",
        f"Media without a matched sidecar: {len(orphans)}",
        "",
        "Matches:",
    ]
    for item in matches:
        used = item["used"].isoformat() if item["used"] else "NO DATE"
        geo = ""
        if item["geo"]:
            lat, lon, _alt = item["geo"]
            geo = f"  gps={lat:.6f},{lon:.6f}"
        lines.append(
            f"  {item['media'].relative_to(source)}  <-  {item['json'].name}  "
            f"{item['used_source'] or 'no-time'}={used}{geo}"
        )
    if unmatched_json:
        lines.append("")
        lines.append("Unmatched JSON:")
        for path in unmatched_json:
            try:
                rel = path.relative_to(source)
            except ValueError:
                rel = path
            lines.append(f"  {rel}")
    if orphans:
        lines.append("")
        lines.append("Media without a matched sidecar:")
        for path in orphans:
            try:
                rel = path.relative_to(source)
            except ValueError:
                rel = path
            lines.append(f"  {rel}")

    print("\n".join(lines))

    if not args.apply:
        print("\nDry run only. Re-run with --apply to copy and tag into --output.", file=sys.stderr)
        return 0

    output.mkdir(parents=True, exist_ok=True)
    errors = []
    copied = 0
    tagged = 0
    for item in matches:
        dest = safe_output_path(source, output, item["media"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item["media"], dest)
        copied += 1
        if item["used"]:
            stamp = item["used"].timestamp()
            try:
                os.utime(dest, (stamp, stamp))
            except OSError as exc:
                errors.append(f"{dest}: utime failed ({exc})")
            if use_exif:
                err = apply_exiftool(dest, item["used"], item["geo"])
                if err:
                    errors.append(f"{dest}: exiftool: {err}")
                else:
                    tagged += 1
                    # exiftool also sets FileModifyDate; nothing more to do
    if args.copy_unmatched_media:
        for path in orphans:
            dest = safe_output_path(source, output, path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
            copied += 1

    report_path = output / "photos-timestamp-report.txt"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nCopied {copied} file(s). Embedded EXIF/GPS on {tagged} file(s).", file=sys.stderr)
    print(f"Wrote {report_path}", file=sys.stderr)
    if errors:
        print(f"{len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
