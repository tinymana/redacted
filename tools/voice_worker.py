"""Records lines with Chatterbox Turbo, the free voice maker Your Weather Live already put on the streaming PC. It's run with that show's Python, not the newsroom's.
   Reads one job per line: {"who", "text", "mood", "out"}. Answers one line per job, and leaves when there are no more, so the graphics card is handed back."""
import json, os, sys, wave
import numpy as np, torch, perth
if getattr(perth, "PerthImplicitWatermarker", None) is None: perth.PerthImplicitWatermarker = perth.DummyWatermarker
from chatterbox.tts_turbo import ChatterboxTurboTTS
HERE = os.path.dirname(os.path.abspath(__file__)); say = lambda d: print("TPN:" + json.dumps(d), flush=True)
model = ChatterboxTurboTTS.from_pretrained(device=os.environ.get("YW_DEVICE") or ("cuda" if torch.cuda.is_available() else "cpu")); conds = {}
for w, f in (("W", "walter"), ("V", "vivian")): model.prepare_conditionals(os.path.join(HERE, "voices", f + "_ref.wav")); conds[w] = model.conds
say({"ready": True})
HOT = {"excited": .92, "alarm": .95, "proud": .86, "dry": .7, "soft": .7, "grave": .6, "firm": .72, "deflate": .75}
for raw in sys.stdin:
    j = json.loads(raw); why = ""
    for n in range(3):                                          # a bad take is thrown away and tried again
        try:
            model.conds = conds[j["who"]]; kw = {"temperature": HOT[j["mood"]]} if j.get("mood") in HOT else {}
            try: a = model.generate(j["text"], **kw)
            except TypeError: a = model.generate(j["text"])
            a = a.squeeze(0).cpu().numpy().astype(np.float64); sr = model.sr; loud = np.where(np.abs(a) > .01)[0]
            if not len(loud) or len(a) / sr > 8 + len(j["text"]) * .17: raise ValueError("that take came out wrong")
            with wave.open(j["out"] + ".tmp", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
            os.replace(j["out"] + ".tmp", j["out"]); why = ""; break
        except Exception as e: why = str(e)[:200] or repr(e)
    say({"ok": not why, "why": why})
