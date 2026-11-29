---
name: own-your-google
description: >
  Guide a user through backing up a Google account with Google Takeout. Use
  when they want to export or archive Gmail, Contacts, Calendar, Photos,
  Drive, or other Google data; choose Takeout options (products, formats,
  archive size, delivery, schedule); or post-process and verify a Takeout
  archive.
license: MIT
metadata:
  version: "1.0"
  source: "https://agentskills.io"
---

# Own your Google

A portable agent skill for backing up a Google account with official Google Takeout.

Walk the user through an official [Google Takeout](https://takeout.google.com) export, then through storage, verification, and optional post-processing. This skill is generic: never assume a particular person, email, path, or machine.

Official help (re-check if the UI disagrees): [Download your Google data](https://support.google.com/accounts/answer/3024190). If a control, label, or limit is not listed here, say so and tell the user to check the current Takeout UI. Do not invent options.

## Principles

- **Interview first.** Do not tell the user to click **Create export** until every variable below is decided and they have confirmed the plan.
- **Takeout itself is Google-official and safe.** Direct them only to `https://takeout.google.com` (or the same page reached from Google Account settings).
- **Never ask for a Google password, 2FA code, or recovery code.** The user signs in and clicks in their own browser. Do not complete Takeout on their behalf unless they have already saved files to a path they asked you to read.
- **Do not upload, share, or delete their archive** unless they explicitly ask for that specific action.
- **Subscription-OAuth warning (separate from Takeout):** never advise signing into unofficial third-party tools, coding agents, or proxies with a Google / Gemini / Antigravity *subscription login*. That can violate Google's terms and has been associated with account restrictions. API keys issued by Google (or a permitted gateway) are a different path; this skill does not set them up. Got Your Back and rclone need their *own* OAuth clients — see Ongoing backups below.
- Scripts in `scripts/` are **read-only on originals**. They write only to a separate output directory the user chooses.
- Prefer open, portable formats the user can open without a Google account.

When you need more detail, read the matching file rather than guessing:

- `references/formats.md` — product formats, Drive conversion, Gmail labels
- `references/post-processing.md` — MBOX, Photos timestamps, checksums, commands
- `references/troubleshooting.md` — failures, expiry, Workspace, Advanced Protection

## 1. Interview and decide (do this first)

Ask only what is still unknown. Offer the default and a one-line reason. Record the answers as a plan and show it back for confirmation.

### 1. Goal and account type

- **Goal:** one-time snapshot (default for a first backup or before a risk event) vs ongoing protection (scheduled Takeout and/or incremental Gmail/Drive tools later).
- **Account type:** personal Google Account vs work/school (Google Workspace). A Workspace admin can disable Takeout or hide products. If the page is blocked or products are missing, stop and have them ask their admin (or use the organization's official export). Do not try to bypass that.
- **Advanced Protection Program:** scheduled exports are unavailable; Google schedules a one-time archive two days out. Confirm if they use it.

### 2. Which products to include

Takeout pre-selects products the account uses. The user can deselect, or deselect all and tick only what they need.

**Recommended default for a "decades of personal history" backup:** Mail (Gmail), Contacts, Calendar, Google Photos, Keep, and (if they use them) Chrome and YouTube. Treat **Drive as an explicit choice**, not an automatic yes:

- **Include Drive in Takeout** when they want Google Docs/Sheets/Slides converted in bulk, or a single archive of everything.
- **Back up Drive manually** (Drive for desktop, copy, or rclone) when they already copy ordinary files themselves and want a smaller Takeout. **Warn:** native Docs, Sheets, and Slides in Drive are not real files. A Finder or Explorer copy often yields `.gdoc`, `.gsheet`, and `.gslides` shortcuts that are useless without Google. Those must be converted (File → Download in each file, or a one-time Takeout of Drive with conversion on).
- They can also run two exports: one without Drive, one Drive-only with conversion.

Google's help still mentions an optional **All data included** control for exporting only part of a product (some labels, albums, or folders). The UI has changed over time — check the current Takeout UI. If subset controls are absent, export the whole product and sort later.

**Shared drives and files the user does not own** may be incomplete or absent. Check the current UI and, later, `archive_browser.html`.

### 3. Formats per product

Have them open each selected product's format control (often **Multiple formats**) and set:

| Product | Default to recommend | Why |
| --- | --- | --- |
| Mail (Gmail) | MBOX (usually the only mail format) | Portable; labels are kept in headers (see formats reference) |
| Contacts | vCard (`.vcf`), plus CSV if they also want a spreadsheet | vCard opens in almost every contacts app |
| Calendar | iCalendar (`.ics`) | One file per calendar; widely importable |
| Drive | Convert Docs/Sheets/Slides to Office (`docx` / `xlsx` / `pptx`) unless they prefer PDF or OpenDocument (`odt` / `ods` / `odp`) | Office and ODF are editable without Google; PDF is for lock-in-place copies. Exact choices: check the current UI |
| Photos | Originals (plus the JSON sidecars Takeout always adds) | Do not skip the JSON; it holds dates, albums, and edits |
| Keep, Chrome, YouTube, My Activity, others | Leave Takeout defaults unless they have a reason to change | Confirm in the UI and later in `archive_browser.html` |

YouTube: if videos are missing, they may need to switch to the Brand Account that owns the channel, then export again.

### 4. Delivery method

Options officially documented: **Send download link via email**, **Add to Drive**, **Add to Dropbox**, **Add to OneDrive**, **Add to Box**. Check the current UI for anything else.

- **Default: email download link** when the goal is a copy *outside* Google. The link expires in **about 7 days**, and each archive may be downloaded **only 5 times**. They must download every part promptly to storage they control.
- **Add to Drive** is convenient but **counts against Google storage** and is a poor *primary* copy if they are trying to reduce dependence on Google. If they use it, they should still copy the files off Google before the account is closed or lost.
- Dropbox, OneDrive, or Box: fine if they already trust that account. Remind them the folder should not be shared; for Box enterprise, an admin may still see the files. After the upload, Google is no longer responsible for the archive (it falls under the other provider's terms). Box may lower the max part size to that account's upload limit, and files larger than that limit may be skipped.

### 5. Frequency

- **One-time archive** (default) for a first backup.
- **Scheduled exports:** automatically create an archive of the selected data **every 2 months for one year**; the first archive is created immediately. Put a reminder at about month 11 to start a new schedule (Google's help does not describe auto-renewal). Not available under Advanced Protection.
- **Photos-only incremental schedule:** Google documents a way to schedule automatic exports of *new and updated* Photos data if **Google Photos is the only product selected**. Check the current UI if they want this.

### 6. File type and archive size

**File type:** `.zip` or `.tgz`.

- **Default: `.zip`.** Opens on Windows, macOS, and Linux without extra tools; you can list contents before extracting.
- **`.tgz`** (`.tar.gz`): fine on Linux and macOS; Windows 11 version 23H2 and later can extract it in File Explorer, but older Windows needs 7-Zip or similar. Google also warns that **tgz archives cannot have Unicode characters in file names** — avoid tgz if Photos or Drive likely contain non-English names. Prefer `.tgz` only when they want fewer awkward zip-split issues on Unix and have confirmed names are ASCII-safe.

**Archive size** (maximum size of each *part*, not of the whole export): **1, 2, 4, 10, or 50 GB**. This does not shrink the data; larger than the limit is split into numbered parts (`…-001.zip`, `…-002.zip`, …). All parts are required.

- **Default for large (multi-year) accounts: 50 GB**, so there are fewer files to download. Needs a stable connection and a destination filesystem that accepts files that large.
- **10 GB** is a reasonable middle ground if 50 GB parts would be painful to retry.
- **2 GB** (often the UI default — verify) or **4 GB** if downloads fail often, or if any copy will land on **FAT32** (4 GB file size limit).
- **Do not choose 10 or 50 GB parts** if they will store parts on FAT32.

A `.zip` part larger than 4 GB needs Zip64. Modern OS extractors handle that; some older tools and FAT32 drives do not.

### 7. Storage plan (decide where files will live *before* the link arrives)

Recommend the **3-2-1 rule**: 3 copies, on 2 different media, with 1 offsite copy that is **not only on Google**.

- Local: computer plus an external drive. Format guidance: **exFAT** for a drive shared across Windows, macOS, and Linux; **NTFS** (Windows), **APFS** (macOS), or **ext4** (Linux) for a single-OS disk. **Avoid FAT32** for Takeout parts (4 GB limit).
- Offsite: a *non-Google* cloud (Backblaze B2, iCloud, Dropbox, OneDrive, etc.) or a drive stored somewhere else.
- Optional encryption at rest: VeraCrypt, `age`, a macOS encrypted disk image, BitLocker, or LUKS. Encrypt *after* download and verification, and keep the passphrase off the same disk as the archive. Do not invent tool-specific click paths; point at official docs.

Leave enough free disk for the archive **plus** extraction (often roughly 2× the download size, more if they also make converted photo copies).

### 8. Post-processing they want (optional, after download)

Ask now so the plan includes time for it:

- Verify part counts, sizes, and checksums (`scripts/verify_archive.py`).
- Compare rough counts with the Google UI (mail, photos, contacts).
- Open or convert MBOX (Thunderbird with ImportExportTools NG, or EML/Maildir).
- Fix Photos timestamps / filesystem dates from JSON sidecars (`scripts/fix_photos_timestamps.py`), writing into a **separate** output folder.
- Confirm Drive conversion produced real `.docx` / `.xlsx` / `.pptx` (or ODF/PDF), not `.gdoc` shortcuts.

### 9. Optional ongoing incremental backups

Not a substitute for a first Takeout snapshot:

- **Gmail:** [Got Your Back (GYB)](https://github.com/GAM-team/got-your-back) can pull mail incrementally. It requires the user to create **their own Google Cloud OAuth project** and authorize it. Follow GYB's current README; do not reuse some other app's client secrets or tokens.
- **Drive:** [rclone](https://rclone.org/) can sync Drive to a folder they control. Same rule: their own OAuth client, not a borrowed or unofficial "Google login" in an AI tool.

## 2. Confirm the plan

Show a short checklist (goal, account type, products, Drive choice, formats, delivery, frequency, file type and part size, storage destinations, post-processing, ongoing tools). Wait for confirmation. Then give click-by-click instructions for Takeout only.

## 3. Walk through Takeout

The user does these steps in their browser:

1. Sign in to the correct Google Account and open [takeout.google.com](https://takeout.google.com).
2. Deselect products they do not want. Set format options on the ones they keep (especially Drive conversion).
3. **Next step.** Set delivery, frequency, file type, and archive size as planned.
4. **Create export** (or **Link accounts and create an export** for Dropbox/OneDrive/Box). They may be asked to re-enter a password or complete 2-Step Verification — they do that themselves.
5. Wait. Google emails a link when it is ready. Officially this can take **a few minutes to a few days**; most people receive it the same day. Large mail/photo/Drive accounts often take longer. Changes made after the request may be missing from this archive.

Do not leave the plan at "you'll get an email." Tell them: download **every numbered part** as soon as the mail arrives; do not wait until day 6; do not download more than five times; copy to the planned local and offsite locations; then verify.

## 4. After the archive is ready

1. Download every part into one folder. Confirm the sequence is complete (`-001`, `-002`, … with no gaps). A failed or leftover part can make the export look finished when it is not.
2. Run `python3 scripts/verify_archive.py <folder-or-files> --output <report-dir>` (read-only on the archive; writes the report only under `--output`).
3. Extract to a disk with enough space. Prefer extracting all parts into one tree. Google recommends using a **desktop computer**, not only a phone. Open `archive_browser.html` if present — it documents formats in *this* export.
4. Spot-check: open a sample of mail, contacts, calendar, photos, and converted Drive files.
5. Only after a successful verify, copy to the second and offsite locations. Then optionally encrypt those copies.
6. If they asked for Photos date fixes or MBOX import, follow `references/post-processing.md` and use the scripts with a separate output directory.

## 5. What you should not do

- Do not change DNS, account recovery, or Google Account deletion as part of this skill.
- Do not run GYB, rclone, or any OAuth tool against an account until the user agrees to create their own Cloud project and has read that tool's current docs.
- Do not treat "Add to Drive" plus leaving the zip there as a complete backup.

## 6. Troubleshooting (short)

Export stuck, partial, or failed: wait if it is still within a couple of days; then request a **new** export, optionally with fewer products or a smaller part size, or a different delivery method. Expired or over-downloaded links cannot be extended — request a new archive. Details: `references/troubleshooting.md`.
