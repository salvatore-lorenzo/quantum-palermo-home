"""Add new events (conferences, workshops, schools, courses, seminars) to the site from filled-in forms.

Each event is a folder in python/newevents/ (start one with --new, or --seminar) holding the
form, event.txt, the images it names (banner, partner logos) and, optionally, the programme,
program.txt. A seminar without images can also be a single form python/newevents/<name>.txt.
For each event the script
  - writes data/events/<id>.yaml: the id is seminar-<year>-<month>-<speaker> for a seminar,
    otherwise it comes from the short name (qtw2027) or the title;
  - copies the images to assets/images/events/<id>/ (the banner as banner.<ext>);
  - moves the folder (or the form) to python/newevents/added/.
Upcoming and past events are sorted out by the site from the dates: nothing to do later.
A form with an error is left where it is, and nothing is written for it. An event that already
has a file in data/events/ is not changed: edit it by hand.

Usage:
  python3 python/newevents.py                           process every event in python/newevents/
  python3 python/newevents.py FOLDER|FORM [...]         process these events (they can be anywhere)
  python3 python/newevents.py --dry-run [...]           show what would be written, change nothing
  python3 python/newevents.py --new "QTW2027"           start the folder python/newevents/qtw2027/
  python3 python/newevents.py --seminar "Maria Rossi"   start a seminar by Maria Rossi
"""

import argparse
import datetime
import re
import sys
import tempfile
import textwrap
from pathlib import Path

import forms
import sitedb
from forms import FormError, rel

INBOX = Path(__file__).resolve().parent / "newevents"
ADDED = INBOX / "added"
TEMPLATE = INBOX / "_template.txt"
PROGRAM_TEMPLATE = INBOX / "_program_template.txt"
FORM_NAME = "event.txt"
PROGRAM_NAME = "program.txt"
IMAGE_DIR = sitedb.ROOT / "assets" / "images" / "events"

KINDS = ["conference", "workshop", "school", "course", "seminar", "other"]
SINGLE = ["kind", "title", "short", "start", "end", "time", "venue", "city", "speaker", "series",
          "series_directors", "website", "registration", "banner"]
LISTS = ["directors", "logos"]
PALERMO = {"venue": "Department of Physics and Chemistry, University of Palermo", "city": "Palermo, Italy"}


def parse_form(text):
  return forms.parse_form(text, SINGLE, LISTS, "description",
                          renames={"date": "start", "acronym": "short", "organizers": "directors",
                                   "location": "venue", "abstract": "description"})


def parse_time(text):
  # "15:00", "15.00", "15" -> "15:00"; None if not a time
  match = re.match(r"^(\d{1,2})(?:[:.h](\d{2}))?$", text.strip())
  if not match or int(match.group(1)) > 23 or int(match.group(2) or 0) > 59:
    return None
  return f"{int(match.group(1)):02d}:{match.group(2) or '00'}"


# ---------------------------------------------------------------- the programme

def parse_program(text):
  """[{date, slots}] from the text of program.txt; FormError lists the lines that are wrong."""
  days, errors, talk, abstract = [], [], None, []

  def end_talk():
    if talk is not None and abstract:
      talk["abstract"] = " ".join(abstract)

  for n, line in enumerate(text.lstrip("﻿").replace("\r\n", "\n").split("\n"), 1):
    if not line.strip() or line.strip().startswith("#"):
      continue
    if line[0] in " \t":
      if talk is None:
        errors.append(f"line {n}: indented text (an abstract) must follow a talk: '{line.strip()}'")
      else:
        abstract.append(line.strip())
      continue
    end_talk()
    talk, abstract = None, []
    stripped = line.strip()
    date = forms.parse_date(stripped)
    if date:
      days.append({"date": date, "slots": []})
      continue
    parts = forms.split_item(stripped)
    if not days:
      errors.append(f"line {n}: the programme must start with the date of the first day (YYYY-MM-DD)")
      break
    if not re.search(r"\d", parts[0]):
      errors.append(f"line {n}: a slot starts with its time, e.g. 9:30 - 10:20 | ...: '{stripped}'")
    elif len(parts) == 2 and parts[1]:
      days[-1]["slots"].append({"time": parts[0], "break": parts[1]})
    elif len(parts) == 3 and parts[1] and parts[2]:
      talk = {"time": parts[0], "speaker": parts[1], "title": parts[2]}
      days[-1]["slots"].append(talk)
    else:
      errors.append(f"line {n}: write a talk as  time | speaker | title  and a break as  time | text: '{stripped}'")
  end_talk()
  if errors:
    raise FormError("program.txt: " + "\n".join(errors))
  return days


# ---------------------------------------------------------------- building the record

def event_id(kind, short, title, start, speaker):
  if kind == "seminar":
    return f"seminar-{start[:7]}-{sitedb.slugify(speaker)}"
  if short:
    return sitedb.slugify(short)
  base = "-".join(sitedb.slugify(title).split("-")[:5])
  return base if re.search(r"\d{4}", base) else f"{base}-{start[:4]}"


def build(form):
  """(id, record) from a parsed form, without images and programme; FormError lists everything that is wrong."""
  errors = []
  kind = form.get("kind", "").lower()
  if kind not in KINDS:
    errors.append(f"'kind' is '{form.get('kind', '')}': it must be one of {', '.join(KINDS)}")
  speaker = " ".join(form.get("speaker", "").split())
  title = " ".join(form.get("title", "").split())
  if not title and kind == "seminar" and speaker:
    title = f"Seminar by {speaker}"
  if not title:
    errors.append("'title' is empty")
  if kind == "seminar" and not speaker:
    errors.append("'speaker' is empty: a seminar needs one")
  start = forms.parse_date(form.get("start", ""))
  if not start:
    errors.append(f"'start' is '{form.get('start', '')}': write the first day as YYYY-MM-DD")
  end = forms.parse_date(form["end"]) if form.get("end") else ""
  if form.get("end") and not end:
    errors.append(f"'end' is '{form['end']}': write the last day as YYYY-MM-DD")
  elif start and end and end < start:
    errors.append(f"'end' ({end}) is before 'start' ({start})")
  time = parse_time(form["time"]) if form.get("time") else ""
  if form.get("time") and not time:
    errors.append(f"'time' is '{form['time']}': write it as 15:00")
  elif kind == "seminar" and not time:
    errors.append("'time' is empty: a seminar needs its start time, e.g. 15:00")
  if errors:
    raise FormError("\n".join(errors))

  record = {
    "title": title,
    "short": form.get("short", ""),
    "kind": kind,
    "start": f"{start}T{time}:00" if time else start,
    "end": end if end != start else "",
    "venue": form.get("venue", ""),
    "city": form.get("city", ""),
    "series": form.get("series", ""),
    "series_directors": form.get("series_directors", ""),
    "directors": form.get("directors", []),
    "speaker": speaker,
    "website": forms.link(form["website"]) if form.get("website") else "",
    "registration": forms.link(form["registration"]) if form.get("registration") else "",
    "logos": [],  # filled in by add_images
    "description": form.get("description", ""),
    "program": [],  # filled in from program.txt
  }
  return event_id(kind, record["short"], title, start, speaker), record


def add_images(form, folder, record, images):
  """Add the banner and the partner logos of a form to `images`, and to the record."""
  banner = form.get("banner") or forms.image_in(folder, ["banner"])
  if banner:
    images.add(banner, "banner")
  for item in form.get("logos", []):
    name = images.add(item, search=True)
    if name:
      record["logos"].append(name)
  images.check()


def warnings_for(record, images):
  warnings = []
  start = record["start"][:10]
  last = record["end"] or start
  today = datetime.date.today().isoformat()
  if last < today:
    warnings.append(f"the event is over ({last}): it will be listed under past events")
  if record["kind"] != "seminar" and "banner" not in [Path(n).stem for n in images.names()]:
    warnings.append("no banner: the cards will show the plain background")
  for day in record["program"]:
    if not start <= day["date"] <= last:
      warnings.append(f"program.txt: the day {day['date']} is outside the dates of the event ({start} to {last})")
  if not record["description"] and not record["program"]:
    warnings.append("the description is empty")
  return warnings


# ---------------------------------------------------------------- main

def process(path, dry_run):
  form_path = forms.form_in(path, FORM_NAME, exclude=[PROGRAM_NAME])
  folder = form_path.parent
  form = parse_form(form_path.read_text(encoding="utf-8"))
  eid, record = build(form)
  target = sitedb.record_path("events", eid)
  if target.exists():
    raise FormError(f"{rel(target)} already exists: edit it by hand (or delete it to add the event again)")
  program = folder / PROGRAM_NAME
  if folder.resolve() != INBOX.resolve() and program.is_file():
    record["program"] = parse_program(program.read_text(encoding="utf-8"))
  image_dir = IMAGE_DIR / eid

  with tempfile.TemporaryDirectory() as tmp:
    images = forms.Images(folder, tmp, [d for d in IMAGE_DIR.glob("*") if d.is_dir()])
    add_images(form, folder, record, images)
    warnings = warnings_for(record, images)

    if dry_run:
      print(f"would write data/events/{eid}.yaml  (from {rel(form_path)}):\n")
      print(textwrap.indent(sitedb.dump(record), "    "))
      for line in images.describe(image_dir):
        print(f"      {line}")
    else:
      images.copy_to(image_dir, unique_stems=["banner"])
      sitedb.write_record("events", eid, record)
      print(f"wrote {rel(target)}  (from {rel(form_path)})")
      if images.items:
        print(f"      copied {len(images.items)} image(s) to {rel(image_dir)}/: {', '.join(images.names())}")
      if record["program"]:
        talks = sum(1 for day in record["program"] for slot in day["slots"] if "speaker" in slot)
        print(f"      programme: {len(record['program'])} day(s), {talks} talk(s)")
      forms.archive_from(form_path, INBOX, ADDED)
  for warning in warnings:
    print(f"      warning: {warning}")


def new_event(name, seminar):
  slug = f"seminar-{sitedb.slugify(name)}" if seminar else sitedb.slugify(name)
  folder = INBOX / slug
  if folder.exists():
    sys.exit(f"{rel(folder)}/ already exists")
  text = TEMPLATE.read_text(encoding="utf-8")
  if seminar:
    fill = {"kind": "seminar", "speaker": name, **PALERMO}
  else:
    fill = {"short" if len(name.split()) == 1 else "title": name}
  for field, value in fill.items():
    text = re.sub(rf"^{field}:[^\n]*", f"{field}: {value}", text, count=1, flags=re.M)
  folder.mkdir(parents=True)
  (folder / FORM_NAME).write_text(text, encoding="utf-8")
  if not seminar:
    (folder / PROGRAM_NAME).write_text(PROGRAM_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
  extra = "" if seminar else f", the programme in {PROGRAM_NAME}"
  print(f"wrote {rel(folder / FORM_NAME)}: fill it in (images in the same folder{extra}), then run\n"
        f"    python3 python/newevents.py")


def main():
  parser = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                   formatter_class=argparse.RawDescriptionHelpFormatter,
                                   epilog="\n".join(__doc__.split("\n")[1:]))
  parser.add_argument("events", nargs="*", type=Path,
                      help="event folders or forms (default: everything in python/newevents/)")
  parser.add_argument("--dry-run", action="store_true", help="show what would be done, change nothing")
  parser.add_argument("--new", metavar="NAME", help="start a new event folder for NAME (short name or title)")
  parser.add_argument("--seminar", metavar="SPEAKER", help="start a new seminar folder for SPEAKER")
  args = parser.parse_args()

  if args.new or args.seminar:
    return new_event(args.seminar or args.new, bool(args.seminar))
  paths = args.events or forms.inbox_items(INBOX)
  if not paths:
    print(f"no events in {rel(INBOX)}/: start one with  python3 python/newevents.py --new \"QTW2027\"")
    return
  return forms.run(paths, process, args.dry_run,
                   "check the new pages with  hugo server  (Events page), then commit the changes")


if __name__ == "__main__":
  sys.exit(main())
