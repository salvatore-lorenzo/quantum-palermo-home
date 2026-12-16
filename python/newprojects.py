"""Add new research projects to the site from filled-in forms.

Each project is a folder in python/newprojects/ (start one with --new) holding the form,
project.txt, and the images it names: logo, figures, funding logos.
For each project the script
  - writes data/projects/<id>.yaml, where the id comes from the acronym (or the title);
  - copies the images to assets/images/projects/<id>/ (the logo as logo.<ext>; .heic is converted to .jpg);
  - moves the folder to python/newprojects/added/.
Team members are given by name or id, research lines by id or name: both are checked against
data/people/ and data/research/. A form with an error is left where it is, and nothing is
written for it. A project that already has a file in data/projects/ is not changed: edit it by hand.

Usage:
  python3 python/newprojects.py                         process every project in python/newprojects/
  python3 python/newprojects.py FOLDER|FORM [...]       process these projects (they can be anywhere)
  python3 python/newprojects.py --dry-run [...]         show what would be written, change nothing
  python3 python/newprojects.py --new "QuCom"           start the folder python/newprojects/qucom/
"""

import argparse
import re
import sys
import tempfile
import textwrap
from pathlib import Path

import forms
import sitedb
from forms import FormError, rel

INBOX = Path(__file__).resolve().parent / "newprojects"
ADDED = INBOX / "added"
TEMPLATE = INBOX / "_template.txt"
FORM_NAME = "project.txt"
IMAGE_DIR = sitedb.ROOT / "assets" / "images" / "projects"

STATUSES = ["active", "ended"]
SINGLE = ["acronym", "title", "programme", "date", "status", "website", "logo"]
LISTS = ["team", "research", "figures", "funding_logos"]


def parse_form(text):
  return forms.parse_form(text, SINGLE, LISTS, "body",
                          renames={"program": "programme", "funding": "funding_logos", "description": "body"})


# ---------------------------------------------------------------- building the record

def people_index():
  # {id, name key of a name or alias: person id}
  index = {}
  for pid, person in sitedb.records("people").items():
    index[pid] = pid
    for name in [person.get("name", "")] + list(person.get("aliases") or []):
      if name:
        index.setdefault(sitedb.match_key(name), pid)
  return index


def research_index():
  # {id, lowercase short name, lowercase title: research line id}
  index = {}
  for rid, line in sitedb.records("research").items():
    index[rid] = rid
    for name in (line.get("short"), line.get("title")):
      if name:
        index[name.lower()] = rid
  return index


def build(form):
  """(id, record) from a parsed form, without the images; FormError lists everything that is wrong."""
  errors = []
  acronym = form.get("acronym", "")
  title = " ".join(form.get("title", "").split()) or acronym
  if not title:
    errors.append("'acronym' and 'title' are both empty")
  date = forms.parse_date(form.get("date", ""), day_required=False)
  if not date:
    errors.append(f"'date' is '{form.get('date', '')}': write the start date as YYYY-MM-DD")
  status = (form.get("status") or "active").lower()
  if status not in STATUSES:
    errors.append(f"'status' is '{status}': it must be active or ended")

  people = people_index()
  team = []
  for item in form.get("team", []):
    pid = people.get(item.lower()) or people.get(sitedb.match_key(item)) or people.get(sitedb.slugify(item))
    if not pid:
      errors.append(f"team: '{item}' is not in data/people/ (add the person first: python3 python/newpeople.py)")
    elif pid not in team:
      team.append(pid)

  lines = research_index()
  research = []
  for item in form.get("research", []):
    if item.lower() in lines:
      research.append(lines[item.lower()])
    else:
      errors.append(f"research: unknown line '{item}' (lines: {', '.join(sorted(sitedb.records('research')))})")

  if errors:
    raise FormError("\n".join(errors))

  project_id = sitedb.slugify(acronym or title)
  record = {
    "acronym": acronym,
    "title": title,
    "programme": form.get("programme", ""),
    "date": date,
    "status": status,
    "website": forms.link(form["website"]) if form.get("website") else "",
    "team": team,
    "research": research,
    "figures": [],        # filled in by add_images
    "funding_logos": [],  # filled in by add_images
    "body": form.get("body", ""),
  }
  return project_id, record


def add_images(form, folder, record, images):
  """Add the logo, figures and funding logos of a form to `images`, and to the record."""
  logo = form.get("logo") or forms.image_in(folder, ["logo"])
  if logo:
    images.add(logo, "logo")
  for item in form.get("figures", []):
    parts = forms.split_item(item)
    name = images.add(parts[0], search=True)
    if name:
      record["figures"].append({"file": name, "caption": parts[1] if len(parts) > 1 else ""})
  for item in form.get("funding_logos", []):
    name = images.add(item, search=True)
    if name:
      record["funding_logos"].append(name)
  images.check()


# ---------------------------------------------------------------- main

def process(path, dry_run):
  form_path = forms.form_in(path, FORM_NAME)
  form = parse_form(form_path.read_text(encoding="utf-8"))
  project_id, record = build(form)
  target = sitedb.record_path("projects", project_id)
  if target.exists():
    raise FormError(f"{rel(target)} already exists: edit it by hand (or delete it to add the project again)")
  image_dir = IMAGE_DIR / project_id

  with tempfile.TemporaryDirectory() as tmp:
    images = forms.Images(form_path.parent, tmp, [d for d in IMAGE_DIR.glob("*") if d.is_dir()])
    add_images(form, form_path.parent, record, images)

    warnings = []
    if "logo" not in [Path(n).stem for n in images.names()]:
      warnings.append("no logo: the project card will have an empty logo area")
    if not record["body"]:
      warnings.append("the description (body) is empty")
    if not record["team"]:
      warnings.append("the team is empty")

    if dry_run:
      print(f"would write data/projects/{project_id}.yaml  (from {rel(form_path)}):\n")
      print(textwrap.indent(sitedb.dump(record), "    "))
      for line in images.describe(image_dir):
        print(f"      {line}")
    else:
      images.copy_to(image_dir, unique_stems=["logo"])
      sitedb.write_record("projects", project_id, record)
      print(f"wrote {rel(target)}  (from {rel(form_path)})")
      if images.items:
        print(f"      copied {len(images.items)} image(s) to {rel(image_dir)}/: {', '.join(images.names())}")
      forms.archive_from(form_path, INBOX, ADDED)
  for warning in warnings:
    print(f"      warning: {warning}")


def new_project(name):
  folder = INBOX / sitedb.slugify(name)
  if folder.exists():
    sys.exit(f"{rel(folder)}/ already exists")
  folder.mkdir(parents=True)
  text = TEMPLATE.read_text(encoding="utf-8")
  field = "acronym" if len(name.split()) == 1 else "title"
  text = re.sub(rf"^{field}:[^\n]*", f"{field}: {name}", text, count=1, flags=re.M)
  (folder / FORM_NAME).write_text(text, encoding="utf-8")
  print(f"wrote {rel(folder / FORM_NAME)}: fill it in, put the logo (logo.png) and the other images in\n"
        f"{rel(folder)}/, then run\n    python3 python/newprojects.py")


def main():
  parser = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                   formatter_class=argparse.RawDescriptionHelpFormatter,
                                   epilog="\n".join(__doc__.split("\n")[1:]))
  parser.add_argument("projects", nargs="*", type=Path,
                      help="project folders or forms (default: every folder in python/newprojects/)")
  parser.add_argument("--dry-run", action="store_true", help="show what would be done, change nothing")
  parser.add_argument("--new", metavar="NAME", help="start a new project folder for NAME (acronym or title)")
  args = parser.parse_args()

  if args.new:
    return new_project(args.new)
  paths = args.projects or forms.inbox_items(INBOX)
  if not paths:
    print(f"no projects in {rel(INBOX)}/: start one with  python3 python/newprojects.py --new \"ACRONYM\"")
    return
  return forms.run(paths, process, args.dry_run,
                   "check the new pages with  hugo server  (Projects page), then commit the changes")


if __name__ == "__main__":
  sys.exit(main())
