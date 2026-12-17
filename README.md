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

## Start the newsroom

Windows: double-click `START_NEWSROOM.bat`. Mac: `START_NEWSROOM.command`. You need [Python](https://www.python.org/downloads/) (tick "Add python.exe to PATH") and a copy of this repository made with GitHub Desktop or `git clone`. The dashboard opens at http://127.0.0.1:8010 and answers only on that computer.

1. **The collector brings in records by itself.** Every six hours it checks the FBI Vault, the Federal Register, the House Oversight Committee and a short list of official reports. It goes only where programs are allowed, slowly. The Justice Department's own library is off limits to it: that site asks visitors to confirm their age and asks programs not to page through its lists. Anything else goes in the inbox folder the window prints: PDFs, text files, folders or zips. The House Oversight Committee's big releases are one download each: open the backup (Dropbox) link on its press release, download only the `TEXT` folder, and drop the zip in the inbox.
   - **The tip line.** Twice an hour it asks [Epstein Exposed](https://epsteinexposed.com)'s free public API about one kind of paperwork, and moves the matching records we already hold to the front of the reading line. A lead with no official page behind it is dropped. Nothing of theirs is stored, sent to Claude or put on air. Their terms ask for credit, which is on the website. Pausing the collector pauses this too.
2. **Pages are read and counted on your computer**, free. The page and food-word counters go up, copies left out.
3. **Autopilot does the rest**, if `.env` has an `ANTHROPIC_API_KEY`. It reads the records, writes scenes, checks them, records them and puts them on air. Nothing waits for a person. It stays in a narrow lane: a scene that names a real person, touches on the victims or a death, or accuses anybody is sent back to be fixed, and skipped if it can't be. It airs up to `REDACTED_NEW_SCENES_A_DAY` new scenes (8), and the newest 18 stay in the loop.
   - **Cost.** Haiku does the reading, writing and checking. One last reading of each finished scene is by Sonnet, for about a cent. `REDACTED_MAX_USD_A_DAY` (50 cents) is a hard stop. The older `REDACTED_DAILY_USD` is ignored.
   - **Voices.** Free, on the PC that has Your Weather Live. `tools/voices/` holds the samples they copy. Without Your Weather Live it needs an `ELEVENLABS_API_KEY`.
4. **Page counts and food words** go to the website every hour.
5. Turn autopilot off on the Research desk to approve every scene yourself, including ones that name people.

**Space on the drive.** Records are kept, because every claim has to point back to its page. The newsroom stops collecting at `REDACTED_MAX_GB` (50), or sooner if the drive has under 20 GB free. Old voice files clear themselves after two weeks. The Research desk shows what it is using.

While the newsroom is running, `http://127.0.0.1:8010/broadcast/?obs` is the same show with counters that update every minute. Use that address in OBS on the same computer.

What leaves your computer: pages that passed the privacy check go to the Claude API with private details masked. Contact details, ID and account numbers, birth dates and addresses are blacked out and the rest of the page is read. Pages about victims, minors or anyone's health stay locked, with the pages next to them. The locked drawer never does. Records and drafts stay in `REDACTED_HOME`, never in this public repository.

## Change or add a segment

1. Edit or add a file in `content/segments/`, and put its id in `content/schedule.json`.
2. Record it: `python tools/voice.py --engine kokoro my-segment` (free scratch voices), `--engine takes` (the recorded takes in `takes/`), `--engine local` (Walter and Vivian on the streaming PC, free) or `--engine eleven` (records new lines, needs your ElevenLabs key). Needs `numpy scipy soundfile` and ffmpeg.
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
