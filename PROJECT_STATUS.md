# Status: December 16, 2026

## Working and tested

**Phase 1, the broadcast**
- Live 3D show in any modern browser: both hosts, the bunker, lip sync, blinks, eye contact, gestures, listening
- Automatic director with 17 camera setups, including split screen and a full-screen document camera
- Titles, segment cards, captions, lower thirds, evidence colors with the page behind each claim, repeats labelled, AI disclosure
- One shared clock. Every viewer and the OBS stream see the same moment. It needs no server
- 7 segments on air, about 9 minutes. The first real investigation, "Thirty Days", is written and waiting for approval. It is kept out of this public repository until then
- Opinion lines are labelled on screen, must follow a sourced fact, and may not name a person
- Final voices: "Walter Graves (REDACTED)" and "Vivian Cross (REDACTED)" in ElevenLabs. 133 takes are kept in `takes/`, each checked word for word by speech recognition
- Website: live player, files with page search, timeline, evidence board, corrections, page counter, the Naughty List

**Phase 2, the newsroom**
- Import of PDF and text, page text, scanned pages, fingerprints, duplicates, near copies, versions, full-text search, retry and crash recovery
- Text hidden under black bars is dropped before anything is stored
- Private details, possible victims or minors, and pictures go to a locked drawer
- Claims need the exact words from an approved page. Green needs two independent records. Anything naming a person needs a recorded reply and a second confirmation
- Withdrawing a record takes down every claim and segment built on it, and posts a notice
- Producer dashboard with password, approval, emergency stop, corrections and a full log

## Choices that differ from the brief

- **Plain web pages instead of React, and one database file instead of PostgreSQL and Redis.** This matches the other channels and runs on one PC with nothing to install but Python.
- **No automatic downloads from justice.gov.** The library asks visitors to confirm their age. You download, the newsroom imports. It can check whether the listing page changed.
- **The Naughty List counts paperwork, never people.** Section 8 of the brief rules out suspect rankings.

## Not built yet

- Phase 3: the AI research agents, automatic script writing, spending limits. Scripts so far were written by hand with Claude
- Semantic search, viewer questions and voting, picture-in-picture
- Final recording of "Thirty Days", after its script is approved and its facts are rechecked
- YouTube stream, automatic restart, monitoring, off-site backup
- Host memory beyond what is in the scripts

## Not tested

- A real iPhone or iPad, and real graphics hardware. All checks ran on a software renderer
- Any real DOJ document. Every record used in testing was invented
- The dashboard on Windows, and "Send to the website" against GitHub
