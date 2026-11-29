#!/usr/bin/env python3
"""Read-only verification of a Google Takeout archive.

Inspects zip/tgz parts and/or an extracted Takeout tree. Writes a report
and SHA-256 checksums only under --output (required when any file is
created). Never modifies input files.
"""

from __future__ import annotations

import argparse
import os
import hashlib
import re
import sys
import tarfile
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


PART_RE = re.compile(
    r"^(?P<stem>.*?)(?P<num>-\d{3})(?P<ext>\.(?:zip|tgz|tar\.gz))$",
    re.IGNORECASE,
)
MBOX_FROM_RE = re.compile(rb"^From ")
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
POINTER_EXT = {".gdoc", ".gsheet", ".gslides", ".gdraw", ".gform", ".gtable", ".gsite"}
CHUNK = 8 * 1024 * 1024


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



def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{n} B"


def list_input_paths(raw: list[str]) -> tuple[list[Path], list[Path], list[Path]]:
    """Return (archive_files, extracted_roots, other_files)."""
    archives: list[Path] = []
    roots: list[Path] = []
    other: list[Path] = []
    seen: set[Path] = set()

    def add_file(path: Path) -> None:
        resolved = path.resolve()
        if resolved in seen:
            return
        seen.add(resolved)
        suffix = "".join(path.suffixes).lower()
        if suffix in {".zip", ".tgz", ".tar.gz"} or path.suffix.lower() in {
            ".zip",
            ".tgz",
        }:
            archives.append(path)
        else:
            other.append(path)

    for item in raw:
        path = Path(item)
        if not path.exists():
            raise FileNotFoundError(f"Not found: {path}")
        if path.is_dir():
            nested = [
                p
                for p in sorted(path.iterdir())
                if p.is_file()
                and (
                    p.suffix.lower() in {".zip", ".tgz"}
                    or p.name.lower().endswith(".tar.gz")
                )
            ]
            if nested:
                for archive in nested:
                    add_file(archive)
            # Always consider a directory as a possible extracted tree too.
            roots.append(path)
        else:
            add_file(path)
    return archives, roots, other


def group_parts(archives: list[Path]) -> list[str]:
    lines = []
    groups: dict[str, list[tuple[int, Path]]] = {}
    singles: list[Path] = []
    for path in archives:
        match = PART_RE.match(path.name)
        if match:
            key = (match.group("stem") + match.group("ext")).lower()
            groups.setdefault(key, []).append((int(match.group("num")[1:]), path))
        else:
            singles.append(path)

    for key, items in sorted(groups.items()):
        items = sorted(items, key=lambda pair: pair[0])
        numbers = [num for num, _ in items]
        expected = list(range(1, max(numbers) + 1))
        missing = [n for n in expected if n not in numbers]
        lines.append(f"Sequence '{key}': {len(items)} part(s) found ({numbers[0]:03d}–{numbers[-1]:03d})")
        if missing:
            rendered = ", ".join(f"{n:03d}" for n in missing)
            lines.append(f"  WARNING: missing part(s): {rendered}")
        else:
            lines.append("  All part numbers in this range are present.")
        if numbers[0] != 1:
            lines.append("  WARNING: sequence does not start at 001.")
    for path in singles:
        lines.append(f"Unnumbered archive: {path.name}")
    return lines


def iter_zip_names(path: Path):
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            yield info.filename, info.file_size, info.is_dir()


def iter_tar_names(path: Path):
    with tarfile.open(path, "r:*") as archive:
        for info in archive.getmembers():
            yield info.name, info.size, info.isdir()


def count_mbox_messages(path: Path) -> int:
    count = 0
    with path.open("rb") as handle:
        for line in handle:
            if MBOX_FROM_RE.match(line):
                count += 1
    return count


def classify_name(name: str) -> str:
    lower = name.lower().replace("\\", "/")
    base = Path(lower).name
    suffix = Path(lower).suffix
    if base.endswith("/"):
        return "dir"
    if base == "archive_browser.html":
        return "browser"
    if suffix == ".mbox" or lower.endswith(".mbox"):
        return "mbox"
    if suffix == ".json" or lower.endswith(".json"):
        return "json"
    if suffix in POINTER_EXT:
        return "pointer"
    if suffix in MEDIA_EXT:
        return "media"
    if suffix in {".vcf", ".csv"} and "contact" in lower:
        return "contacts"
    if suffix == ".ics":
        return "calendar"
    if suffix in {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".pdf"}:
        return "office"
    return "other"


def summarize_names(entries: list[tuple[str, int, bool]]) -> dict:
    counts: Counter[str] = Counter()
    bytes_by: Counter[str] = Counter()
    browser = []
    pointers = []
    mboxes = []
    top_levels: Counter[str] = Counter()
    for name, size, is_dir in entries:
        if is_dir:
            counts["dir"] += 1
            continue
        kind = classify_name(name)
        counts[kind] += 1
        bytes_by[kind] += size
        normalized = name.replace("\\", "/")
        if kind == "browser":
            browser.append(normalized)
        elif kind == "pointer":
            pointers.append(normalized)
        elif kind == "mbox":
            mboxes.append((normalized, size))
        parts = [p for p in normalized.split("/") if p]
        if "Takeout" in parts:
            idx = parts.index("Takeout")
            if idx + 1 < len(parts):
                top_levels[parts[idx + 1]] += 1
        elif parts:
            top_levels[parts[0]] += 1
    return {
        "counts": counts,
        "bytes_by": bytes_by,
        "browser": browser,
        "pointers": pointers,
        "mboxes": mboxes,
        "top_levels": top_levels,
    }


def walk_extracted(root: Path) -> list[tuple[str, int, bool]]:
    entries: list[tuple[str, int, bool]] = []
    for path in root.rglob("*"):
        rel = str(path.relative_to(root))
        if path.is_dir():
            entries.append((rel + "/", 0, True))
        elif path.is_file():
            entries.append((rel, path.stat().st_size, False))
    return entries


def format_summary(title: str, summary: dict) -> list[str]:
    lines = [title]
    counts: Counter = summary["counts"]
    if summary["browser"]:
        lines.append("  archive_browser.html: found (" + ", ".join(summary["browser"][:5]) + ")")
    else:
        lines.append("  archive_browser.html: NOT found (may still be in another part or not extracted)")
    interesting = [
        ("media", "Photo/video files"),
        ("json", "JSON files (sidecars and other metadata)"),
        ("mbox", "MBOX files"),
        ("contacts", "Contact files (name heuristic)"),
        ("calendar", "Calendar .ics files"),
        ("office", "Converted/office documents"),
        ("pointer", "Google shortcut files (.gdoc and similar)"),
        ("other", "Other files"),
    ]
    for key, label in interesting:
        if counts.get(key):
            lines.append(f"  {label}: {counts[key]} ({human_size(summary['bytes_by'][key])})")
    if counts.get("media") and counts.get("json") is not None:
        media = counts["media"]
        json_count = counts.get("json", 0)
        # Photos trees usually have about one sidecar per item, plus extra album JSON.
        # A large imbalance is only a hint.
        if media and json_count == 0:
            lines.append("  NOTE: media found but no JSON sidecars in this set.")
        elif media and json_count < media * 0.5:
            lines.append(
                f"  NOTE: JSON count ({json_count}) is much lower than media count ({media}). "
                "Sidecars may be in another part, or this tree is not a Photos export."
            )
    if summary["pointers"]:
        lines.append(
            "  WARNING: Google Drive shortcut files present. Native Docs/Sheets/Slides "
            "were probably not converted. Re-export Drive with conversion enabled."
        )
        for name in summary["pointers"][:15]:
            lines.append(f"    - {name}")
        if len(summary["pointers"]) > 15:
            lines.append(f"    … and {len(summary['pointers']) - 15} more")
    if summary["top_levels"]:
        lines.append("  Top-level folders (under Takeout/ if present):")
        for name, count in summary["top_levels"].most_common(30):
            lines.append(f"    {name}: {count} file(s)")
    return lines


def count_extracted_mbox(root: Path) -> list[str]:
    lines = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() == ".mbox":
            try:
                n = count_mbox_messages(path)
            except OSError as exc:
                lines.append(f"  Could not read {path}: {exc}")
                continue
            lines.append(f"  {path}: {n} message separator(s) (lines starting with 'From ')")
    return lines


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify Google Takeout archive parts or an extracted folder (read-only on inputs)."
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Archive files (.zip/.tgz), a folder of parts, and/or an extracted Takeout directory",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Directory to write report.txt and checksums.sha256 (must not overlap any input path)",
    )
    parser.add_argument(
        "--list-all",
        action="store_true",
        help="Include a full member listing in the report (can be long)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        archives, roots, other = list_input_paths(args.paths)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2

    if other:
        print("Skipping unrecognized files:", file=sys.stderr)
        for path in other:
            print(f"  {path}", file=sys.stderr)

    if not archives and not roots:
        print("No archives or directories to inspect.", file=sys.stderr)
        return 2

    if args.output:
        output = Path(args.output)
        # User-supplied inputs plus discovered archive files and directory roots.
        seen: set[str] = set()
        candidates: list[Path] = []
        for path in [Path(raw) for raw in args.paths] + list(archives) + list(roots):
            key = os.path.realpath(path)
            if key not in seen:
                seen.add(key)
                candidates.append(path)
        for path in candidates:
            if paths_overlap(output, path):
                print(overlap_error(output, path, "input"), file=sys.stderr)
                return 2

    report: list[str] = [
        "Google Takeout archive verification",
        f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')}",
        "Inputs:",
    ]
    for item in args.paths:
        report.append(f"  {item}")
    report.append("")

    checksum_lines: list[str] = []
    if archives:
        report.append("== Archive files ==")
        report.extend(group_parts(archives))
        report.append("")
        report.append("Checksums and sizes:")
        combined_entries: list[tuple[str, int, bool]] = []
        for path in archives:
            try:
                digest = sha256_file(path)
            except OSError as exc:
                report.append(f"  {path.name}: ERROR reading file ({exc})")
                continue
            size = path.stat().st_size
            report.append(f"  {path.name}: {human_size(size)}  sha256={digest}")
            checksum_lines.append(f"{digest}  {path.name}")
            try:
                if path.suffix.lower() == ".zip":
                    names = list(iter_zip_names(path))
                else:
                    names = list(iter_tar_names(path))
            except (zipfile.BadZipFile, tarfile.TarError, OSError) as exc:
                report.append(f"    ERROR opening archive: {exc}")
                continue
            report.append(f"    Members: {sum(1 for n in names if not n[2])} file(s), {sum(1 for n in names if n[2])} dir(s)")
            combined_entries.extend(names)
            if args.list_all:
                report.append("    Listing:")
                for name, size, is_dir in names:
                    mark = "/" if is_dir else f" {human_size(size)}"
                    report.append(f"      {name}{'' if is_dir else ' —'}{mark if is_dir else mark}")
        if combined_entries:
            report.append("")
            report.extend(format_summary("== Contents across all readable archive parts ==", summarize_names(combined_entries)))
        report.append("")

    # Extracted trees: skip a root that only exists because it held the zip parts,
    # unless it also looks like an extracted export.
    for root in roots:
        looks_extracted = (root / "Takeout").is_dir() or (root / "archive_browser.html").is_file()
        if not looks_extracted:
            # If the directory is only a container for archives, mention it briefly.
            if archives and all(
                (p.resolve().parent == root.resolve()) for p in archives
            ):
                report.append(f"== Directory {root} ==")
                report.append("  Treated as a folder of archive parts (no extracted Takeout/ tree found).")
                report.append("")
                continue
        report.append(f"== Extracted tree: {root} ==")
        entries = walk_extracted(root)
        file_count = sum(1 for e in entries if not e[2])
        report.append(f"  Files: {file_count}")
        report.extend(format_summary("  Inventory:", summarize_names(entries)))
        mbox_lines = count_extracted_mbox(root)
        if mbox_lines:
            report.append("  MBOX message counts:")
            report.extend(mbox_lines)
        if args.list_all:
            report.append("  Listing:")
            for name, size, is_dir in entries:
                if is_dir:
                    report.append(f"    {name}")
                else:
                    report.append(f"    {name} — {human_size(size)}")
        report.append("")

    report.append("Notes")
    report.append("- This script does not change input files.")
    report.append("- MBOX counts are separator counts, not a guarantee from Gmail.")
    report.append("- Compare photo/mail/contact totals with the Google UI; small differences can be normal.")
    report.append("- Re-run after extraction to count MBOX messages and spot .gdoc leftovers.")
    text = "\n".join(report) + "\n"
    sys.stdout.write(text)

    if args.output:
        out = Path(args.output)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.txt").write_text(text, encoding="utf-8")
        if checksum_lines:
            (out / "checksums.sha256").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
        print(f"Wrote {out / 'report.txt'}", file=sys.stderr)
        if checksum_lines:
            print(f"Wrote {out / 'checksums.sha256'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
