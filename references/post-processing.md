# Post-processing a Takeout archive

Do this only after every archive part is downloaded. Work on **copies**. The bundled scripts refuse to write into the source tree.

## Verify first

From a shell, in a copy of this skill or with paths adjusted:

```sh
python3 scripts/verify_archive.py /path/to/takeout-parts-or-extracted --output /path/to/report-dir
```

The script is read-only on the input. It writes a text report and SHA-256 checksums under `--output` only.

It checks, as applicable:

- Numbered parts are present with no gaps, plus each part's size
- SHA-256 of each archive file
- A listing of member files (zip or tgz) or a walk of an extracted tree
- Presence of `archive_browser.html`
- Rough Gmail message counts (MBOX `From ` separators)
- Photo/video counts vs JSON sidecar counts (mismatches are flagged, not treated as proof of loss)
- Leftover `.gdoc` / `.gsheet` / `.gslides` shortcuts that suggest Drive conversion was off

Then compare rough counts with the Google UI (Gmail message count, Photos item count, Contacts count, Calendar list). Exact equality is not always possible (Trash/Spam choices, items added after the request, Brand Accounts, shared items). Record the comparison in the report notes if the user cares.

Keep the checksum file with each backup copy so a later bit rot check is possible:

```sh
# After copying, in a shell — example only; do not overwrite the originals
sha256sum -c /path/to/report-dir/checksums.sha256
```

## Extracting

- Extract all parts into one directory so `Takeout/Mail`, `Takeout/Drive`, and so on reassemble.
- Need roughly as much free space as the extracted tree (often similar to, or larger than, the compressed parts). Photos and videos barely shrink.
- Use a desktop OS extractor. For `.tgz` on older Windows, use 7-Zip (or similar). macOS Archive Utility and modern Windows 11 can open `.tgz`.
- Zip64 (zip parts over 4 GB) needs a modern extractor.

## Gmail MBOX

Options, from least to most conversion:

1. **Leave the MBOX as the archival form** and also keep the zip/tgz parts plus checksums.
2. **Open in Thunderbird:** install Thunderbird, then an importer such as [ImportExportTools NG](https://addons.thunderbird.net/en-US/thunderbird/addon/importexporttools-ng/). Import the MBOX and, if the add-on version supports it, map `X-Gmail-Labels`. Check the add-on's current documentation — label import is not universal.
3. **Convert to `.eml` files or Maildir** if the user wants one-file-per-message or a format other tools index. Do this with a dedicated converter the user chooses; spot-check headers and attachments. A common approach is Thunderbird import followed by an export from the add-on, or a small script that splits on MBOX separators. Do not invent a one-off parser for "From " lines unless you handle `From ` escaping correctly.

Searchability: an MBOX alone is awkward to search. Thunderbird, Apple Mail (import), or a Maildir + `notmuch`/`mu` index makes decades of mail usable offline.

## Contacts and Calendar

- Import `.vcf` into the user's contacts app; keep the file too.
- Import each `.ics` into the target calendar. All-day events and time zones deserve a spot-check.

## Google Photos timestamps

Many files already contain camera EXIF dates. Takeout still adds JSON, and the filesystem date is often the download time. To write dates (and optional GPS) into **copies**:

```sh
# Dry run (default): print the planned mapping, write nothing to media
python3 scripts/fix_photos_timestamps.py --source /path/to/extracted/Takeout --output /path/to/photos-out

# After the user accepts the plan:
python3 scripts/fix_photos_timestamps.py --source /path/to/extracted/Takeout --output /path/to/photos-out --apply
```

Requirements for embedded EXIF/GPS tags: [ExifTool](https://exiftool.org/) on `PATH`. Without ExifTool, `--apply` can still copy files and set filesystem modification times; the script will say so.

The script:

- Never modifies files under `--source`
- Matches old `*.json` sidecars, newer `*.supplemental-metadata.json` names, truncated sidecar names, and common `(1)` mismatches
- Prefers `photoTakenTime.timestamp` over `creationTime`
- Copies media into `--output`, preserving relative paths, then tags the copies

Other GUI tools exist (for example community "Google Photos Takeout Helper" apps). They are optional; if used, the same rule applies: write to a new folder, keep originals.

## Drive files

- Confirm converted Docs/Sheets/Slides open in Office or LibreOffice.
- If you find `.gdoc` / `.gsheet` / `.gslides` files, conversion was not applied. Re-export Drive only, with formats set, or open each file in Google and use File → Download.
- JSON next to Drive files is metadata (sharing, etc.). Keep it with the archive.

## Encryption (optional, after verify)

Examples the user can choose among (point at official docs; do not invent click-by-click):

- [VeraCrypt](https://www.veracrypt.fr/) container on an external drive
- [`age`](https://github.com/FiloSottile/age) for encrypting a tarball of the verified tree
- macOS encrypted disk image, Windows BitLocker To Go, or Linux LUKS on a dedicated volume

Store the passphrase separately from the disk. An encrypted copy can *be* the offsite copy; keep at least one verified plaintext or separately decryptable copy they can still open if that tool is lost.

## What not to "clean up" too early

Keep until the user is satisfied with the extracted, verified tree:

- All numbered archive parts
- Checksums
- JSON sidecars
- `archive_browser.html`
