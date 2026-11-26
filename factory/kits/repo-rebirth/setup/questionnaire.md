# Setup questionnaire

Run `rrs.py setup` to answer these interactively, or `rrs.py setup --set key=value ...`.
Answers go to `$RRS_HOME/config/config.json`; every new run freezes a copy in its own `_config/`.
Each question maps to one setting the code actually reads.

| Setting | Question | Default |
|---|---|---|
| `author` | Your name for licenses and certificate signatures | `Your Name` |
| `license` | Default license for rebuilds (SPDX id) | `MIT` |
| `mode` | Default autonomy: manual, guarded or auto | `guarded` |
| `projects_root` | Folder where rebuilds are created | `~/projects` |
| `deploy_target` | Deploy target written into deploy.sh: vercel, cloudflare, fly or vps | `vercel` |
| `online` | Use online lookups (OSV malware DB, registry licenses): true/false | `False` |
| `commercial` | Rebuilds are for commercial use by default: true/false | `False` |
| `skip_reviews` | Skip stage 10 review mining: true/false | `False` |

Prose settings (read by the agent at stages 05, 06, 07 and 12): edit `stack.md`, `style.md`, `brand.md` and `license.md` in the same folder.
API tokens for stage 10 are environment variables, listed in `sources.md`. Never put them in these files.
