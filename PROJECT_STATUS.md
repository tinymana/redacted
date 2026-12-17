# Status: December 16, 2026

## Working and tested

**Phase 1, the broadcast**
- Live 3D show in any modern browser: both hosts, the bunker, lip sync, blinks, eye contact, gestures, listening
- Automatic director with 17 camera setups, including split screen and a full-screen document camera
- Titles, segment cards, captions, lower thirds, evidence colors with the page behind each claim, repeats labelled, AI disclosure
- One shared clock. Every viewer and the OBS stream see the same moment. It needs no server
- 6 segments on air, about 8 and a half minutes. The first real investigation, "Thirty Days", was approved by the owner, rechecked and put on air on December 16, 2026
- The four practice segments are retired. Their scripts stay here for testing, and invented records are public only while a practice segment airs
- Opinion lines are labelled on screen, must follow a sourced fact, and may not name a person
- Final voices: "Walter Graves (REDACTED)" and "Vivian Cross (REDACTED)" in ElevenLabs. 205 takes are kept in `takes/`, each checked word for word by speech recognition
- Website: live player, files with page search, timeline, evidence board, corrections, page counter, the Naughty List, the Word Count
- The Word Count: food words tallied as pages are read, on the bunker screen, the strip and the website. Presented as a count, not a code. A script that treats a food word as a code can't air

**Phase 2, the newsroom**
- Import of PDF and text, page text, scanned pages, fingerprints, duplicates, near copies, versions, full-text search, retry and crash recovery
- Text hidden under black bars is dropped before anything is stored
- Private details are blacked out and the rest of the page is read. Possible victims or minors, health details, passport and license numbers, and pictures stay in a locked drawer
- Claims need the exact words from an approved page. Green needs two independent records. Anything naming a person needs a recorded reply and a second confirmation
- Withdrawing a record takes down every claim and segment built on it, and posts a notice
- Producer dashboard with password, approval, emergency stop, corrections and a full log

**Phase 3, the research desk** (tested with a stand-in for Claude, never yet with a real key)
- The collector: finds and fetches new public records every six hours from the FBI Vault, Federal Register, House Oversight Committee and a short official list
- Drop-in inbox for folders and zips, and a fetcher for openly posted PDFs that obeys robots rules and refuses age-gated pages
- Reader, writer and a separate checker, with a daily spending limit checked before every request
- Notes must match the page word for word. Private details are masked, and the locked drawer is never sent
- Autopilot, at the owner's request: writes, checks, records, airs and publishes with nobody at the desk. It can't name a real person, touch on the victims or a death, or accuse anybody. Turned off, every scene waits for a person
- A size limit for the records, and automatic cleanup of old voice files
- One-click start for Windows and Mac

## Choices that differ from the brief

- **No human approval for ordinary scenes.** The brief asks for human approval of sensitive claims. Autopilot never airs those at all, and the on-air and website notices say that computer checks decide what airs.
- **Plain web pages instead of React, and one database file instead of PostgreSQL and Redis.** This matches the other channels and runs on one PC with nothing to install but Python.
- **No automatic downloads from the Justice Department library.** It asks visitors to confirm their age, its robots file asks programs not to page through its lists, and it no longer offers zip files. Mirror sites are not used, because they can still hold pages that were taken down to protect survivors.
- **The Naughty List counts paperwork, never people.** Section 8 of the brief rules out suspect rankings.

## Not built yet

- Semantic search, viewer questions and voting, picture-in-picture
- YouTube stream, automatic restart, monitoring, off-site backup
- Host memory beyond what is in the scripts

## Not tested

- A real iPhone or iPad, and real graphics hardware. All checks ran on a software renderer
- Any real DOJ document. Every record used in testing was invented
- The research desk with a real Claude key, recording through the ElevenLabs API, the Mac launcher, and "Send to the website" against GitHub
- The collector against the real sites. This build environment can't reach them, and a site may still turn programs away
