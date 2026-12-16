"""Add new group members to the site from filled-in forms.

A form is a text file in python/newpeople/ (start one with --new, or copy
python/newpeople/_template.txt), with the photo next to it under the same name:
python/newpeople/maria-rossi.txt and python/newpeople/maria-rossi.jpg.
For each form the script
  - writes data/people/<id>.yaml, where the id comes from the name (maria-rossi);
  - copies the photo to assets/images/people/<id>.<ext> (a .heic photo is converted to .jpg);
  - adds the id to the `team` of the projects listed in the form (data/projects/);
  - moves the form and its photo to python/newpeople/added/.
A form with an error is left where it is, and nothing is written for it.
A person who already has a file in data/people/ is not changed: edit that file by hand.

Usage:
  python3 python/newpeople.py                       process every form in python/newpeople/
  python3 python/newpeople.py FORM [FORM ...]       process these forms (they can be anywhere)
  python3 python/newpeople.py --dry-run [FORM ...]  show what would be written, change nothing
  python3 python/newpeople.py --new "Maria Rossi"   start the form python/newpeople/maria-rossi.txt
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

INBOX = Path(__file__).resolve().parent / "newpeople"
ADDED = INBOX / "added"
TEMPLATE = INBOX / "_template.txt"
PHOTO_DIR = sitedb.ROOT / "assets" / "images" / "people"

GROUPS = ["faculty", "postdoc", "phd", "student"]
STATUSES = ["current", "alumni"]
LINKS = ["website", "orcid", "scholar", "arxiv", "wos", "github", "linkedin", "twitter"]
# A link given as a bare identifier is turned into an address with these prefixes
LINK_PREFIX = {
  "orcid": "https://orcid.org/",
  "scholar": "https://scholar.google.com/citations?user=",
  "arxiv": "https://arxiv.org/a/",
  "wos": "https://www.webofscience.com/wos/author/record/",
  "github": "https://github.com/",
  "linkedin": "https://www.linkedin.com/in/",
  "twitter": "https://x.com/",
}
SINGLE = ["name", "surname", "role", "group", "status", "email", "photo"] + LINKS
LISTS = ["organizations", "interests", "education", "aliases", "projects"]


def parse_form(text):
  return forms.parse_form(text, SINGLE, LISTS, "bio", renames={"sort": "surname"})


# ---------------------------------------------------------------- building the record

def project_ids():
  # {id or lowercase acronym: project id}
  ids = {}
  for pid, fields in sitedb.records("projects").items():
    ids[pid] = pid
    if fields.get("acronym"):
      ids[fields["acronym"].lower()] = pid
  return ids


def build(form):
  """(id, record, project ids) from a parsed form; FormError lists everything that is wrong."""
  errors = []
  name = " ".join(form.get("name", "").split())
  if not name:
    errors.append("'name' is empty")
  group = form.get("group", "").lower()
  if group not in GROUPS:
    errors.append(f"'group' is '{form.get('group', '')}': it must be one of {', '.join(GROUPS)}")
  status = (form.get("status") or "current").lower()
  if status not in STATUSES:
    errors.append(f"'status' is '{status}': it must be current or alumni")
  email = form.get("email", "")
  if email and not re.match(r"^[^@\s]+@[^@\s]+\.\w+$", email):
    errors.append(f"'email' does not look like an email address: {email}")

  organizations = []
  for item in form.get("organizations", []):
    parts = forms.split_item(item)
    organizations.append({"name": parts[0], "url": forms.link(parts[1]) if len(parts) > 1 and parts[1] else ""})

  education = []
  for item in form.get("education", []):
    entry, texts = {}, []
    for part in [p for p in forms.split_item(item) if p]:
      if re.match(r"^\d{4}$", part):
        entry["year"] = int(part)
      elif re.match(r"(?i)^(https?://|www\.)", part):
        entry["url"] = forms.link(part)
      else:
        texts.append(part)
    if len(texts) != 2:
      errors.append(f"education '{item}': write it as  degree | institution | year | address (optional)")
      continue
    education.append({"degree": texts[0], "institution": texts[1], "url": entry.get("url", ""),
                      "year": entry.get("year", "")})

  known = project_ids()
  projects = []
  for item in form.get("projects", []):
    if item.lower() in known:
      projects.append(known[item.lower()])
    else:
      errors.append(f"unknown project '{item}' (projects: {', '.join(sorted(sitedb.records('projects')))})")

  if errors:
    raise FormError("\n".join(errors))

  person_id = sitedb.slugify(name)
  record = {
    "name": name,
    "sort": form.get("surname") or sitedb.split_name(name)[1],
    "role": form.get("role", ""),
    "group": group,
    "status": status,
    "email": email,
    "links": {kind: forms.link(form[kind], LINK_PREFIX.get(kind)) for kind in LINKS if form.get(kind)},
    "organizations": organizations,
    "interests": form.get("interests", []),
    "education": education,
    "aliases": form.get("aliases", []),
    "bio": form.get("bio", ""),
  }
  return person_id, record, projects


def check_against_site(person_id, record):
  """FormError if the person is already on the site; warnings for names shared with other members."""
  path = sitedb.record_path("people", person_id)
  if path.exists():
    raise FormError(f"{rel(path)} already exists: edit it by hand (or delete it to add the person again)")
  warnings = []
  keys = {sitedb.match_key(n): n for n in [record["name"]] + record["aliases"]}
  for other_id, other in sitedb.records("people").items():
    for other_name in [other.get("name", "")] + list(other.get("aliases") or []):
      if sitedb.match_key(other_name) in keys:
        warnings.append(f"'{keys[sitedb.match_key(other_name)]}' is also a name of data/people/{other_id}.yaml: "
                        "papers by that name would be linked to only one of the two")
  return warnings


def papers_on_site(record):
  # Ids of the publications already on the site that list this person among the authors
  keys = {sitedb.match_key(n) for n in [record["name"]] + record["aliases"]}
  return [pid for pid, paper in sitedb.records("publications").items()
          if any(sitedb.match_key(a) in keys for a in paper.get("authors") or [])]


# ---------------------------------------------------------------- the photo

def find_photo(form_path, form, person_id):
  """The photo of a form: a local Path, a web address, or None."""
  if form.get("photo"):
    return forms.find_image(form["photo"], form_path.parent)
  return forms.image_in(form_path.parent, dict.fromkeys([form_path.stem, person_id]))


def install_photo(source, person_id):
  """Copy (or convert) the photo to assets/images/people/<id>.<ext>; return the new path."""
  with tempfile.TemporaryDirectory() as tmp:
    staged = forms.copy_image(source, Path(tmp) / forms.image_name(source, person_id))
    # Any other photo of this id would be picked up by the site instead of the new one
    for old in PHOTO_DIR.glob(f"{person_id}.*"):
      old.unlink()
      print(f"      removed the old photo {rel(old)}")
    return forms.copy_image(staged, PHOTO_DIR / staged.name)


# ---------------------------------------------------------------- projects

def add_to_team(project_id, person_id):
  """Add the person to the `team` list of a project; False if already there."""
  path = sitedb.record_path("projects", project_id)
  lines = path.read_text(encoding="utf-8").split("\n")
  start = next((i for i, line in enumerate(lines) if re.match(r"^team:\s*$", line)), None)
  if start is None:
    while lines and not lines[-1].strip():
      lines.pop()
    lines += ["team:", f"  - {person_id}", ""]
  else:
    end, pad = start + 1, "  "
    while end < len(lines) and re.match(r"^\s+-\s", lines[end]):
      pad = re.match(r"^(\s+)-", lines[end]).group(1)
      if lines[end].split("-", 1)[1].strip() == person_id:
        return False
      end += 1
    lines.insert(end, f"{pad}- {person_id}")
  path.write_text("\n".join(lines), encoding="utf-8")
  return True


# ---------------------------------------------------------------- main

def process(form_path, dry_run):
  form = parse_form(form_path.read_text(encoding="utf-8"))
  person_id, record, projects = build(form)
  warnings = check_against_site(person_id, record)
  photo = find_photo(form_path, form, person_id)
  papers = papers_on_site(record)

  if dry_run:
    print(f"would write data/people/{person_id}.yaml  (from {rel(form_path)}):\n")
    print(textwrap.indent(sitedb.dump(record), "    "))
    print(f"      photo: {photo or 'none: the page will show the initials'}")
    for pid in projects:
      print(f"      would add {person_id} to the team of data/projects/{pid}.yaml")
  else:
    with tempfile.TemporaryDirectory() as tmp:
      source = forms.fetch(photo, tmp) if photo else None
      target = install_photo(source, person_id) if source else None
    path = sitedb.write_record("people", person_id, record)
    print(f"wrote {rel(path)}  (from {rel(form_path)})")
    print(f"      photo: {rel(target) if target else 'none: the page shows the initials'}")
    for pid in projects:
      if add_to_team(pid, person_id):
        print(f"      added {person_id} to the team of data/projects/{pid}.yaml")
    forms.archive_from(form_path, INBOX, ADDED, extra=[photo] if isinstance(photo, Path) else [])
  if papers:
    print(f"      {len(papers)} paper(s) on the site already list {record['name']} as an author: "
          "they will be linked to the new page")
  for warning in warnings:
    print(f"      warning: {warning}")


def new_form(name):
  path = INBOX / f"{sitedb.slugify(name)}.txt"
  if path.exists():
    sys.exit(f"{rel(path)} already exists")
  text = TEMPLATE.read_text(encoding="utf-8")
  text = re.sub(r"^name:[^\n]*", f"name: {name}", text, count=1, flags=re.M)
  path.write_text(text, encoding="utf-8")
  print(f"wrote {rel(path)}: fill it in, put the photo next to it as {path.stem}.jpg, then run\n"
        f"    python3 python/newpeople.py")


def main():
  parser = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                   formatter_class=argparse.RawDescriptionHelpFormatter,
                                   epilog="\n".join(__doc__.split("\n")[1:]))
  parser.add_argument("forms", nargs="*", type=Path, help="forms to process (default: python/newpeople/*.txt)")
  parser.add_argument("--dry-run", action="store_true", help="show what would be done, change nothing")
  parser.add_argument("--new", metavar="NAME", help="start a new form for NAME from the template")
  args = parser.parse_args()

  if args.new:
    return new_form(args.new)
  paths = args.forms or forms.inbox_items(INBOX, folders=False)
  if not paths:
    print(f"no forms in {rel(INBOX)}/: start one with  python3 python/newpeople.py --new \"Name Surname\"")
    return
  return forms.run(paths, process, args.dry_run,
                   "check the new pages with  hugo server  (People page), then commit the changes")


if __name__ == "__main__":
  sys.exit(main())
