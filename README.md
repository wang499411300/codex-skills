# skill-manager

A Codex skill for managing your installed skills catalogue. Scan, subscribe, unsubscribe, and browse your skills in a categorized markdown dictionary.

## What it does

- **Sync** — Scans all skill directories (user, system, plugin), detects new skills, and regenerates the skill dictionary
- **Subscribe / Unsubscribe** — Toggle which skills appear in your main dictionary view
- **View** — Show all skills, only new ones, or only subscribed ones in terminal
- **Markdown** — Regenerate the categorized markdown dictionary file

## How to install

```bash
# Install via the Codex skill-installer (recommended)
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
  --repo YOUR_USERNAME/REPO_NAME \
  --path skills/skill-manager
```

Or manually copy the `skills/skill-manager/` folder into your `~/.codex/skills/` directory.

## How to use

Once installed, just say things like:

- "sync skills" — scan all skills and update the dictionary
- "show my skills" — view the full skill dictionary
- "show new skills" — see newly detected skills
- "subscribe to skill-name" — add a skill to the main view
- "unsubscribe skill-name" — hide a skill from the main view

## Requirements

- Codex (desktop app or CLI)
- Python 3.8+
- Output files are written to `~/Desktop/codex_skill_dir/` by default

## Files

```
skill-manager/
├── SKILL.md              # Skill instructions and metadata
└── scripts/
    └── skill-manager.py   # Core logic (sync, subscribe, unsubscribe, markdown)
```

## License

MIT
