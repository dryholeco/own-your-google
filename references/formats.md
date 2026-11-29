# Takeout formats and product notes

Confirm every option in the current Takeout UI and, after download, in `archive_browser.html`. This file records official or well-established behavior; if the UI differs, follow the UI.

Official overview: [Download your Google data](https://support.google.com/accounts/answer/3024190).

## Mail (Gmail)

- Export format is **MBOX** (a single mailbox file, sometimes split across archive parts).
- Each message's Gmail labels are stored in an `X-Gmail-Labels` header. This includes cases where a message has **several labels**. Takeout does not duplicate the message once per label.
- Google notes that most mail clients do not natively turn `X-Gmail-Labels` into folders. Some importers and Thunderbird add-ons can map it (see `post-processing.md`).
- Exports include message content, headers, and attachments. Encrypted messages stay encrypted; they are not decrypted in the download.
- Work/school accounts may omit some data. You generally cannot export only one date range in Takeout — if a subset control is not in the UI, export all mail and filter later.
- Gmail help: [Export your data from Gmail](https://support.google.com/mail/answer/10016932).

## Contacts

- **vCard (`.vcf`)** is the portable default and what Google cites as a common, useful format.
- **CSV** is useful as a spreadsheet copy or for some Outlook-style imports.
- Exporting **both** (vCard for apps, CSV for a sheet) is reasonable if the UI allows it; otherwise export vCard and, if needed, request a second Contacts-only export as CSV.

## Calendar

- **iCalendar (`.ics`)**, typically one file per calendar.
- Import into Apple Calendar, Outlook, Thunderbird, Fastmail, and most other calendar apps.

## Drive

- Files originally uploaded (PDFs, images, videos, Office files, and so on) are usually exported as those same files, often with a JSON sidecar for Drive metadata.
- **Google Docs, Sheets, Slides, Drawings, Forms, and Sites are not ordinary files.** In Drive they are cloud objects. Copying them with Drive for desktop or a file manager typically yields `.gdoc`, `.gsheet`, `.gslides` (and similar) **shortcuts** that only open while signed into Google.
- In Takeout, open Drive's format control (often labelled **Multiple formats**) and choose conversion targets. Common choices — **check the current UI**:
  - Docs: Microsoft Word (`.docx`), OpenDocument (`.odt`), PDF, sometimes RTF, HTML, or plain text
  - Sheets: Excel (`.xlsx`), OpenDocument (`.ods`), PDF, sometimes CSV
  - Slides: PowerPoint (`.pptx`), OpenDocument (`.odp`), PDF
  - Drawings and similar: often PDF
  - Forms and Sites: often HTML/CSV or a zip of site HTML
- **Recommendation:** Office formats for an editable archive; OpenDocument if the user prefers fully open formats; PDF when they want a fixed snapshot. They can run two Drive exports if they want both editable and PDF copies.
- Shared drives and items the user does not own may be missing or incomplete. Check the current UI.
- Conversion can slightly change complex layout, fonts, or comments. Spot-check important documents.

## Google Photos

- Takeout delivers the **original** photo and video files plus a **JSON sidecar** for metadata that is not always embedded in the file (comments, some album membership, dates as recorded in Photos, and similar).
- Sidecar names have changed over time. Older exports often used `filename.jpg.json`. Newer exports often use `filename.jpg.supplemental-metadata.json`. Long names may be **truncated**, and numbered duplicates such as `photo(1).jpg` may have awkwardly named JSON (for example `photo.jpg(1).json`). Matching logic belongs in `scripts/fix_photos_timestamps.py`.
- Prefer `photoTakenTime.timestamp` (Unix seconds, UTC) as the capture time. `creationTime` is often the upload or file-creation time, not the shot date.
- Location may appear under `geoDataExif` and/or `geoData`. Values of `0,0` usually mean "no location."
- Google's help notes that the operating system may stamp **file** times with the download time, even when the embedded camera metadata is intact. JSON is still worth applying for items that never had EXIF (many chat and social downloads) and for filesystem dates photo apps sort by.
- Keep the JSON with the archive even after writing tags into *copies* of the media.

## Keep, Chrome, YouTube, My Activity, and others

- Formats vary (often HTML, JSON, or original media). Use `archive_browser.html` and the format control on each product.
- **YouTube:** if videos are missing, the channel may belong to a **Brand Account**. Sign in to the Google Account that owns it, switch to that Brand Account, and export again. Repeat for each Brand Account.
- **Google Groups:** only owners can export a group's messages and membership.
- Deleted items that Google is still wiping, or that are already gone, are not in the archive.
- The archive may omit changes made between the request and the moment Google builds the file (examples Google gives include Drive sharing changes, resolved comments, and added or deleted photos).

## Archive packaging (not a "format" of a product)

- `.zip` or `.tgz`, split at the chosen 1 / 2 / 4 / 10 / 50 GB part size.
- `.tgz` may not support Unicode file names (Google's warning). Prefer `.zip` when names may be non-ASCII.
- Always download every numbered part; a product can spill from one part into the next.
