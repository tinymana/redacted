# REDACTED

A 24-hour puppet newsroom. Walter Graves and Vivian Cross read publicly released government records, one page at a time.
**The documents are real. The reporters are puppets.**

| Path | What it is |
| --- | --- |
| `index.html`, `site.js`, `style.css` | The website, www.watchredacted.com |
| `broadcast/` | The live 3D show. `app.js` is built from `src/` |
| `content/` | Scripts, practice records, claims, schedule. This is what you edit |
| `data/`, `media/` | What the site and the show read. Built, never edited by hand |
| `newsroom/` | The document database and producer dashboard. Runs on your computer |
| `tools/` | Blender exporters, the sound maker and the voice recorder |

## Put the site online

1. On GitHub: **Settings > Pages > Deploy from a branch > main, / (root)**. The `CNAME` file already asks for www.watchredacted.com.
2. At your domain company, add a **CNAME** record for `www` pointing to `tinymana.github.io`, and four **A** records for the bare domain: 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153.

## Stream it to YouTube

In OBS, add a Browser Source at 1920 x 1080: `https://www.watchredacted.com/broadcast/?obs`. Turn on "Control audio via OBS". The show keeps its own clock, so the stream and the website play the same moment.

Useful addresses: `broadcast/?segment=colors` previews one segment, approved or not. Add `&at=30` to start 30 seconds in.

## Open the producer dashboard

```
pip install -r requirements.txt
python -m newsroom.app
```

Open http://127.0.0.1:8010 and choose a password. It only answers on that computer. Add records, read what landed in the locked drawer, check claims, approve segments, stop the broadcast, withdraw a record, and send changes to the website.

Set `REDACTED_HOME` to a folder outside this repository first (see `.env.example`). This repository is public and records must never be committed to it.

## Change or add a segment

1. Edit or add a file in `content/segments/`, and put its id in `content/schedule.json`.
2. Record it: `python tools/voice.py --engine kokoro my-segment` (free scratch voices), `--engine takes` (the recorded takes in `takes/`) or `--engine eleven` (records new lines, needs your ElevenLabs key). Needs `numpy scipy soundfile` and ffmpeg.
3. `python -m newsroom.publish`, then push.

How the hosts talk is in `content/CHARACTERS.md`. A theory line (`"theory": true`) gets a THEORY label and must be answered by the other host within two lines.

An opinion line (`"opinion": true`) gets an OPINION label. It must follow a sourced fact, carry no claim of its own, and never name a person.

A segment airs only if it is approved, recorded, matches its recording, and every record behind it is still public.

## Check the work

```
npm install && npm run build && npm test
python -m pytest tests -q
```

A Tiny Mana Studios production. Not affiliated with any government agency.
