"""Many questions about one recording, answered with one search: for each, what ./locate would write into outcome.json.

    cd sound-cues
    python -m soundcues.many QUESTIONS.json OUT [--data D] [--cores N]

For tests: the same recording with every state, with a hum that is wrong on purpose, with the birds of another one.
QUESTIONS.json holds "audio" and "date", "birds_audio" if the birds need other sound, and "questions", {name: what is
known}, each with any of these:

    "state": "NY"                                       or "region": [38, -80, 42, -73]
    "starts": [[56500, 56530]]                          the allowed starts, in s since the date's midnight UTC
    "hum": true                                         or a made-up one: {"grid": "US-EAST", "start_s": 54000}
    "birds": true                                       or another recording's: the folder OUT/birds of its run

Each answer goes to OUT/NAME.json, and what the birds said to OUT/birds. There are no reports. A question whose answer
is already there is left out, so a run that was cut off can go on.
"""
import argparse
import json
import os
from pathlib import Path

from flyby import run

from . import guide, hints


def answers(recording, plans):
    """{name: (run.Answer, notes)} for {name: guide.Plan}. All questions about the same starts share a sweep."""
    asked, done = {}, {}
    for plan in plans.values():
        for q in (plan.plain, plan.bare, plan.hummed):
            if q:
                asked.setdefault(tuple(q.windows), {})[_key(q)] = q
    for group in asked.values():
        recording.together(list(group.values()))
        done.update((key, run.Answer(recording.ask(q).outcome, None)) for key, q in group.items())
    return {name: guide.settle(lambda q: done[_key(q)], plan) for name, plan in plans.items()}


def _key(q):
    return tuple(q.windows), q.area, q.likely


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, help="the data folder (default: $FLYOVER_DATA or ~/flyover-data)")
    ap.add_argument("--cores", type=int, help="how many processor cores to use (default: all)")
    a = ap.parse_args()
    data = (a.data or Path(os.environ.get("FLYOVER_DATA") or Path.home() / "flyover-data")).expanduser().resolve()
    os.environ["FLYLOC_DATA"] = str(data)                 # the flights are downloaded there too
    spec = json.loads(a.file.read_text(encoding="utf-8"))
    audio, date = Path(spec["audio"]), spec["date"]
    a.out.mkdir(parents=True, exist_ok=True)
    questions = {name: q for name, q in spec["questions"].items() if not (a.out / f"{name}.json").exists()}
    if not questions:
        return

    own, given, said = {}, {}, {}
    if any(q.get("hum") is True for q in questions.values()):
        own["hum"] = hints.from_hum(audio, date, data)
    if any(q.get("birds") is True for q in questions.values()):
        own["birds"] = hints.from_birds(Path(spec.get("birds_audio", audio)), date, data, a.out / "birds")
    others = {q["birds"]: hints.read_birds(Path(q["birds"])) for q in questions.values()
              if isinstance(q.get("birds"), str)}
    for name, q in questions.items():
        if unknown := set(q) - {"state", "region", "starts", "hum", "birds"}:
            raise SystemExit(f"{name}: unknown: {', '.join(sorted(unknown))}")
        known = json.dumps([q.get(k) for k in ("starts", "region", "state")])
        if known not in given:                            # one Area for all who mean the same: they share a sweep
            given[known] = run.question(date, q.get("starts"), q.get("region"), q.get("state"))
        said[name] = {}
        if hum := q.get("hum"):
            said[name]["hum"] = own["hum"] if hum is True else hints.dated(
                hum["grid"], hum["start_s"], f"A made-up hum: {hum['start_s']} s after midnight on {hum['grid']}.", hum)
        if birds := q.get("birds"):
            said[name]["birds"] = own["birds"] if birds is True else others[birds]
        questions[name] = guide.plan(date, given[known], said[name])

    recording = run.Recording(audio, date, data, a.cores)
    for name, (answer, notes) in answers(recording, questions).items():
        out = dict(answer.outcome, notes=notes, line=run.line(answer.outcome)) | guide.facts(said[name])
        (a.out / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
