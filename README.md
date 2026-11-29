# Own your Google

A portable skill that follows the [Agent Skills format](https://agentskills.io) and walks any compatible agent through backing up a Google account with official [Google Takeout](https://takeout.google.com). The agent interviews the user about products, formats, Drive (include vs back up manually), archive size, delivery, schedule, and storage, then guides the Takeout steps and optional verification or photo-date fixes.

The skill is generic. It does not assume a particular person, email address, path, or machine.

Takeout itself is a Google-official export. This package does not sign into Google for the user and does not recommend using a Google or Gemini *subscription login* inside unofficial third-party AI tools.

## Install

Copy the `own-your-google` folder into your agent's skills directory so the folder name stays `own-your-google` (it must match the `name` field in `SKILL.md`). Reload or restart skills if your harness requires that.

Common locations (confirm in your product's docs; these can change):

| Harness | Typical skills directory |
| --- | --- |
| Claude Code | `~/.claude/skills/` or `<project>/.claude/skills/` |
| OpenAI Codex | `~/.codex/skills/` or `<project>/.codex/skills/` |
| OpenCode | `~/.config/opencode/skills/` or `<project>/.opencode/skills/` |
| Cursor and many others | `<project>/.agents/skills/` or the product's documented skills folder |
| Hermes, OpenClaw, OMP, and similar | the agent home or workspace `skills/` directory |

Any agent that implements the [Agent Skills specification](https://agentskills.io/specification) can load this folder.

## What's inside

```
own-your-google/
├── SKILL.md                 # Instructions the agent follows
├── README.md
├── LICENSE                  # MIT
├── references/
│   ├── formats.md           # Product formats, Gmail labels, Drive conversion
│   ├── post-processing.md   # MBOX, Photos dates, checksums
│   └── troubleshooting.md
└── scripts/
    ├── verify_archive.py    # List parts, checksums, inventory (read-only on inputs)
    └── fix_photos_timestamps.py  # Copy Photos media and apply JSON dates to the copies
```

## Helper scripts

Python 3.9+ standard library only. `fix_photos_timestamps.py` will use [ExifTool](https://exiftool.org/) if it is on `PATH` to embed dates and GPS; without it, the script can still copy files and set filesystem modification times.

Both scripts write only under `--output`. They do not modify the original archive or extracted Takeout tree.

```sh
# Checksum parts, flag missing numbers, inventory contents
python3 scripts/verify_archive.py /path/to/parts-or-extracted --output /path/to/report-dir

# Preview Photos date mapping, then apply to a new folder
python3 scripts/fix_photos_timestamps.py --source /path/to/extracted/Takeout --output /path/to/photos-out
python3 scripts/fix_photos_timestamps.py --source /path/to/extracted/Takeout --output /path/to/photos-out --apply
```

## Official Google documentation

- [How to download your Google data](https://support.google.com/accounts/answer/3024190)
- [Export your data from Gmail](https://support.google.com/mail/answer/10016932)

If the Takeout UI disagrees with something in this skill, follow the current UI.

## License

MIT. See `LICENSE`.
