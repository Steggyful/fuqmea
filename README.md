# Fuqmea

Static **HTML / CSS / JavaScript** site (e.g. GitHub Pages). No bundler required for the main pages.

## Layout

| Path | Role |
|------|------|
| `*.html` | Pages (home, games, meme vault, socials, giveaways, legal, etc.) |

## Giveaways (temporarily hidden)

Giveaways are paused. `giveaways.html` and its CSS stay in the repo, but the page is not linked from the site, is marked `noindex`, and is omitted from `sitemap.xml`. Visiting `/giveaways.html` shows “No giveaways running right now.”

To bring giveaways back:

1. Restore the `GIVEAWAYS` nav item on every public page header.
2. Restore the homepage `GIVEAWAYS` button.
3. Restore the original giveaway page content in `giveaways.html`.
4. Remove the `noindex` robots tag from `giveaways.html`.
5. Add `https://fuqmea.com/giveaways.html` back to `sitemap.xml`.
| `assets/css/` | Styles |
| `assets/js/` | Shared UI (`hub.js`, games, cloud client) |
| `assets/images/` | Memes and other images; **`assets/images/gallery.json`** is the meme manifest |
| `tools/` | Small Node/Python helpers (categories helper, hooks setup, one-off patches) |
| `scripts/` | Site helpers, including the daily Discord meme poster |
| `supabase/` | SQL schema, migrations, and **[`supabase/README.md`](supabase/README.md)** for cloud login, wallets, leaderboards |

## Meme vault (`memes.html`)

- **Manifest:** `assets/images/gallery.json` — lists every image under `assets/images/` (except ignored drafts—see below).
- **Regenerate locally:** `npm run gallery` (runs `node generate-gallery.js`).
- **Check without writing:** `npm run gallery:check` (exit code 1 if the manifest would change).
- **Optional Git hook:** `npm run setup-hooks` once — uses `.githooks/pre-push` to refresh the manifest before push.
- **CI:** [`.github/workflows/update-gallery.yml`](.github/workflows/update-gallery.yml) updates the manifest on push when needed.
- **Tags / filters:** Derived from filenames via [`tools/extract-categories.js`](tools/extract-categories.js). Convention: `Tag - Title.ext` or `Tag - Subtag - Title.ext` (segments separated by **` - `**). Details in [`REQUESTS.md`](REQUESTS.md).

## Daily Discord meme

GitHub Actions posts one never-before-posted meme from `assets/images/gallery.json` to Discord every day at **12:00 PM America/Denver**. The workflow is [`.github/workflows/meme-of-day.yml`](.github/workflows/meme-of-day.yml); the poster is [`scripts/meme_of_day.py`](scripts/meme_of_day.py).

- **Schedule:** cron at 18:00 and 19:00 UTC so noon Denver is covered in both MDT and MST. A scheduled run posts only during the 12 o'clock hour in Denver, and never twice on the same Denver date.
- **Gallery:** each run reads the checked-out `gallery.json`, so newly added vault images are eligible automatically.
- **Embed:** title is `😂 MEME OF THE DAY #N`, where `N` is `len(posted)` after recording the new meme. The seeded 2027-01-01 post is `#1`, so the next post is `#2`. The description keeps the [Meme Vault](https://fuqmea.com/memes.html) link and does not include the file name.
- **No repeats:** posted paths are stored in `posted_memes.json` on the **`meme-bot-state`** branch. That keeps daily commits off `main`, so GitHub Pages is not rebuilt on every post. Those daily commits also count as repository activity so GitHub does not disable the scheduled workflow for inactivity. The first successful post creates the branch from [`scripts/meme_of_day_state.seed.json`](scripts/meme_of_day_state.seed.json).
- **Exhausted vault:** if every gallery meme has already been posted, the run fails with `EXHAUSTED` and sends nothing.

### Secret

The webhook is never committed. Add it as a repository Actions secret:

1. GitHub repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**
2. Name: `DISCORD_MEME_WEBHOOK`
3. Value: the Discord webhook URL

If the secret is missing, the run fails with `ERROR missing DISCORD_MEME_WEBHOOK secret`.

### Test run

After this workflow is on `main`: **Actions** → **Meme of the Day** → **Run workflow**. A manual run may post outside noon. The once-per-day guard still applies unless you enable **force**. Enable **dry_run** to print the payload without posting or writing state.

Local dry-run (no webhook, no state write):

```bash
python3 scripts/meme_of_day.py --dry-run --manual --force --state scripts/meme_of_day_state.seed.json
```

### Reset or allow repeats

Edit `posted_memes.json` on the `meme-bot-state` branch:

- **Allow a meme to post again:** remove its path from the `posted` list.
- **Full reset:** replace `posted_memes.json` with the seed file, or with `{"posted": []}`.
- **Allow a second post on the same Denver date:** run the workflow with **force**, or clear `last_posted_denver_date`.

## Cloud games & Supabase

Leaderboards, auth, and settlements use Supabase. Setup is documented only in **[`supabase/README.md`](supabase/README.md)** (not duplicated here).

## Requirements

- **Browser:** open the HTML files directly or serve the repo root with any static server.
- **Node.js:** optional, for gallery scripts and `npm run` helpers (`package.json` has no npm dependencies).

## What belongs in Git

- **Do commit:** site source, `assets/images/` media that should ship, `gallery.json`, workflows, `supabase/` SQL, `tools/` and `scripts/` helpers, `.githooks/`.
- **Do not commit:** secrets (`*.env`), machine-only Supabase CLI state (see [`.gitignore`](.gitignore)), local scratch folders.

To keep drafts out of the vault without deleting them, add patterns to **`.gitignore`** under `assets/images/` (for example a folder or `_*` naming—whatever you agree on).
