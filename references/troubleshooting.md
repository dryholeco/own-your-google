# Troubleshooting Takeout

When in doubt, re-read [Google's help page](https://support.google.com/accounts/answer/3024190) and check the current Takeout UI. Do not invent expiry extensions or hidden retry buttons.

## How long it takes

Google says building the archive can take **a few minutes to a few days**, and that most people get the email the same day. Very large Gmail, Photos, or Drive accounts can run toward the long end. Advanced Protection accounts have one-time archives **scheduled two days in the future**.

If the request is still within that window, wait. Repeatedly creating many overlapping exports can look risky to Google's abuse checks (Google warns that actions that seem risky may be delayed or unavailable).

## Export failed, stuck, or came back empty / partial

1. Confirm which Google Account (and, for YouTube, which Brand Account) was signed in.
2. Look at the Takeout management page (the same site, after sign-in) for a failed or in-progress export — wording varies; check the current UI.
3. Request a **new** export. Google's own advice is that creating another archive often fixes it.
4. If it fails again, shrink the job: fewer products, or a **smaller part size** (2 GB or 4 GB) so each file is easier to build and download. Export Photos, Mail, and Drive as **separate** requests if a combined job dies.
5. Try a different delivery method (email link vs Dropbox / OneDrive / Box). Google suggests trying a third-party storage destination if download is the problem.
6. Work/school: if products are missing or the page is blocked, the **admin may have disabled Takeout**. The user must ask the admin or use the organization's export tools. Do not try to bypass Workspace policy.

## Download link expired or "too many downloads"

- Archives expire in **about 7 days**.
- Each archive may be downloaded **5 times**. After that, request a new one.
- There is no official way to extend a dead link. Create a new export (the new archive reflects current data, not a bit-for-bit redo of the expired one).
- Download **all parts** in one sitting to a stable disk, then copy elsewhere. Do not use the five attempts as a way to seed multiple machines.

## Missing numbered parts

Parts are named in sequence (`…-001`, `…-002`, …). A product can start in one part and continue in the next. If a number is missing, re-download only if attempts remain; otherwise request a new export. Run `scripts/verify_archive.py` on the folder of parts before extracting.

## Cannot open the archive

- Prefer a desktop computer, as Google recommends.
- `.zip`: use a modern extractor (Zip64 for parts over 4 GB). Some old unzip tools and FAT32 disks fail above 4 GB.
- `.tgz`: Linux and macOS handle it natively; Windows 11 23H2+ can extract in File Explorer; older Windows needs 7-Zip or similar. If file names look corrupted or files with non-English names are missing, this may be the Unicode limitation Google documents for tgz — re-export as `.zip`.
- If a part fails CRC or will not open, it is likely a truncated download. Delete that part and download it again (counts toward the five attempts), or re-request the export.

## Photos dates look wrong

Filesystem dates often show the download time. That does not always mean the picture's internal date is wrong. Check EXIF with ExifTool or a photo app. Then run `scripts/fix_photos_timestamps.py` in dry-run mode and apply only to a separate output folder. Unmatched JSON sidecars are common with truncated names and `(1)` duplicates; the script reports them.

## Drive files are tiny shortcuts

`.gdoc`, `.gsheet`, and `.gslides` files are pointers, not documents. Re-export Drive from Takeout with conversion enabled, or download conversions from the Google Docs/Sheets/Slides UI. See `formats.md`.

## Mail labels missing after import

The labels are usually still in the MBOX as `X-Gmail-Labels`. The import tool ignored the header. Try an importer that documents Gmail label support (for example a current ImportExportTools NG release) or keep the MBOX as the label-preserving original. See `post-processing.md`.

## Workspace and organization exports

- Admins can allow or block Takeout per service. A blocked user will not see those products.
- Super administrators who need an organization-wide export should use Google's organization data export tools, not this personal Takeout skill.
- Do not use a personal Takeout of a work account to circumvent employer policy.

## Scheduled exports

- Cadence is **every 2 months for one year**, first run immediately, unless the UI now says otherwise.
- Unavailable under Advanced Protection.
- Photos-only "new and updated data" scheduling requires Photos to be the only selected product (per Google's help).
- Each scheduled archive still expires in about 7 days and has the same download-attempt limit — download promptly every cycle.
- The year ends unless the user starts a new schedule; set a reminder near month 11.

## Security cautions (related, not Takeout bugs)

- Takeout at `takeout.google.com` is official.
- Do not paste archive links into random "download helper" websites.
- Do not authorize unofficial AI tools with a Google *subscription* login. Incremental tools such as GYB or rclone must use an OAuth client the user created, following that tool's current official documentation.
