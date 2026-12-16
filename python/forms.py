"""Shared by newpeople.py, newprojects.py and newevents.py: reading the plain-text forms,
handling their images, and running a script over a set of forms.

A form has one `field: value` per line, lists with one `- item` per line, and a last
free-text field (the bio, the description) that runs to the end of the file.
Lines starting with # and the text after " #" are comments.
"""

import datetime
import re
import shutil
import subprocess
import textwrap
import urllib.request
from pathlib import Path

import sitedb

IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".webp", ".svg"]
CONVERT_EXTS = [".heic", ".heif"]  # converted to .jpg with macOS `sips`
CONTENT_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/svg+xml": ".svg",
                 "image/heic": ".heic", "image/heif": ".heif"}


class FormError(Exception):
  pass


def rel(path):
  # Path relative to the site folder, for the messages
  try:
    return Path(path).resolve().relative_to(sitedb.ROOT)
  except ValueError:
    return path


# ---------------------------------------------------------------- reading a form

def _value(text):
  # A value without its comment: "phd   # faculty, ..." -> "phd" (a # inside a web address stays)
  return re.sub(r"(^|\s+)#.*$", "", text).strip()


def parse_form(text, single, lists, free, renames=None):
  """{field: value} of a form: strings for the `single` fields, lists of strings for the
  `lists` fields, and the text of the `free` field (everything after it)."""
  renames = renames or {}
  form, current = {}, None
  lines = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n")
  for n, line in enumerate(lines, 1):
    if current == free:
      form[free].append(line.rstrip())
      continue
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
      continue
    if stripped.startswith("-"):
      if current not in lists:
        raise FormError(f"line {n}: list item '{stripped}' does not follow a list field ({', '.join(lists)})")
      item = _value(stripped[1:])
      if item:
        form[current].append(item)
      continue
    match = re.match(r"^([A-Za-z_]+)\s*:(.*)$", stripped)
    if not match:
      raise FormError(f"line {n}: expected 'field: value', found '{stripped}'")
    key, value = match.group(1).lower(), match.group(2)
    key = renames.get(key, key)
    if key in form:
      raise FormError(f"line {n}: field '{key}' appears twice")
    if key == free:
      form[free] = [value.strip()] if value.strip() else []
    elif key in lists:
      form[key] = [_value(value)] if _value(value) else []
    elif key in single:
      form[key] = _value(value)
    else:
      raise FormError(f"line {n}: unknown field '{key}' (fields: {', '.join(list(single) + list(lists) + [free])})")
    current = key
  if free in form:
    form[free] = textwrap.dedent("\n".join(form[free])).strip()
  return form


def parse_date(text, day_required=True):
  """"2026-03-01" or "1/3/2026" (also "2026-03" and "2026" if not day_required) -> "2026-03-01"; None if not a date."""
  patterns = [(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", "ymd"), (r"^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$", "dmy")]
  if not day_required:
    patterns += [(r"^(\d{4})-(\d{1,2})$", "ym"), (r"^(\d{4})$", "y")]
  for pattern, order in patterns:
    match = re.match(pattern, text.strip())
    if match:
      parts = dict(zip(order, map(int, match.groups())))
      try:
        return datetime.date(parts["y"], parts.get("m", 1), parts.get("d", 1)).isoformat()
      except ValueError:
        return None
  return None


def split_item(item):
  # "file.png | A caption" -> ["file.png", "A caption"]
  return [part.strip() for part in item.split("|")]


def link(value, prefix=None):
  """A web address: kept if complete, prefix + value for a bare identifier, else https:// + value."""
  if re.match(r"(?i)^https?://", value):
    return value
  if prefix and not re.search(r"[./]", value):
    return prefix + value.lstrip("@")
  return "https://" + value


# ---------------------------------------------------------------- images

def is_url(value):
  return bool(re.match(r"(?i)^https?://", value))


def find_image(value, base_dir, search_dirs=()):
  """An image named in a form: a web address (returned as is) or a local Path.
  A relative path is looked up in base_dir, then by file name in search_dirs."""
  if is_url(value):
    return value
  path = Path(value).expanduser()
  candidates = [path] if path.is_absolute() else [base_dir / path] + [d / path.name for d in search_dirs]
  for candidate in candidates:
    if candidate.is_file():
      if candidate.suffix.lower() not in IMAGE_EXTS + CONVERT_EXTS:
        raise FormError(f"image {candidate.name}: use a .jpg, .png, .webp, .svg or .heic file")
      return candidate
  raise FormError(f"image not found: {value} (looked in {rel(base_dir)})")


def image_in(folder, stems):
  # The first file <stem>.<image extension> in a folder, or None
  for stem in stems:
    for ext in IMAGE_EXTS + CONVERT_EXTS:
      for candidate in (folder / (stem + ext), folder / (stem + ext.upper())):
        if candidate.is_file():
          return candidate
  return None


def download(url, folder):
  """Save the image at url in folder; return its Path (named after the address)."""
  request = urllib.request.Request(url, headers={"User-Agent": "quantum-palermo-site/1.0"})
  with urllib.request.urlopen(request, timeout=30) as response:
    kind = response.headers.get_content_type()
    data = response.read()
  name = Path(url.split("?")[0].rstrip("/")).name or "image"
  ext = CONTENT_TYPES.get(kind) or Path(name).suffix.lower()
  if ext not in IMAGE_EXTS + CONVERT_EXTS:
    raise FormError(f"image {url}: not a .jpg, .png, .webp, .svg or .heic image (server says {kind})")
  path = Path(folder) / f"{sitedb.slugify(Path(name).stem) or 'image'}{ext}"
  path.write_bytes(data)
  return path


def fetch(image, folder):
  # A local Path for an image found by find_image: web addresses are downloaded to folder
  return download(image, folder) if isinstance(image, str) else image


def image_name(source, stem=None):
  """File name the image gets on the site: <stem or a clean version of its name>.<ext>, .jpg if converted."""
  ext = source.suffix.lower()
  ext = ".jpg" if ext in CONVERT_EXTS + [".jpeg"] else ext
  if not stem:
    # Names that are already safe in a web address are kept: finanziato_next.png
    stem = source.stem if re.fullmatch(r"[A-Za-z0-9_-]+", source.stem) else sitedb.slugify(source.stem) or "image"
  return f"{stem}{ext}"


def copy_image(source, target):
  """Copy an image to target, converting .heic to .jpg."""
  target.parent.mkdir(parents=True, exist_ok=True)
  if source.suffix.lower() in CONVERT_EXTS:
    if not shutil.which("sips"):
      raise FormError(f"image {source.name}: cannot convert .heic here; convert it to .jpg first")
    subprocess.run(["sips", "-s", "format", "jpeg", str(source), "--out", str(target)],
                   check=True, capture_output=True)
  else:
    shutil.copyfile(source, target)
  return target


class Images:
  """The images named in a form, each checked (web addresses are downloaded to tmp) and given
  its file name on the site. Errors are collected: call check() once all are added."""

  def __init__(self, folder, tmp, search_dirs=()):
    self.folder, self.tmp, self.search_dirs = folder, tmp, list(search_dirs)
    self.items, self.errors = [], []  # items: [(local Path, file name on the site)]

  def add(self, value, stem=None, search=False):
    """Add an image; return its file name on the site, or None if it has an error.
    With search, a bare file name is also looked up in search_dirs (images of other records)."""
    try:
      image = fetch(find_image(str(value), self.folder, self.search_dirs if search else ()), self.tmp)
    except (FormError, OSError) as error:
      self.errors.append(f"{value}: {error}" if isinstance(error, OSError) else str(error))
      return None
    name = image_name(image, stem)
    if name in self.names():
      self.errors.append(f"two images would be called {name}: rename one of them")
    self.items.append((image, name))
    return name

  def names(self):
    return [name for _, name in self.items]

  def check(self):
    if self.errors:
      raise FormError("\n".join(self.errors))

  def describe(self, target_dir):
    return [f"would copy {rel(image)} to {rel(target_dir / name)}" for image, name in self.items]

  def copy_to(self, target_dir, unique_stems=()):
    """Copy the images to target_dir. For each stem in unique_stems (e.g. "logo") that is among the
    new images, older files <stem>.* are removed first: the site would show any of them."""
    for stem in unique_stems:
      if any(Path(name).stem == stem for name in self.names()):
        for old in target_dir.glob(f"{stem}.*"):
          old.unlink()
    for image, name in self.items:
      copy_image(image, target_dir / name)


# ---------------------------------------------------------------- running a script over forms

def form_in(path, name, exclude=()):
  """The form of a record kept in a folder: path itself if it is a file, else `name` (or the only
  other .txt file, not counting those in `exclude`) in the folder path."""
  if path.is_file():
    return path
  if (path / name).is_file():
    return path / name
  texts = sorted(p for p in path.glob("*.txt") if not p.name.startswith("_") and p.name not in exclude)
  if len(texts) != 1:
    raise FormError(f"no {name} in {rel(path)}/")
  return texts[0]


def inbox_items(inbox, folders=True):
  """The forms waiting in an inbox: its .txt files and (with folders) its sub-folders, except
  added/ and names starting with _ or ."""
  return sorted(p for p in inbox.iterdir()
                if not p.name.startswith(("_", ".")) and p.name != "added"
                and ((folders and p.is_dir()) or p.suffix == ".txt"))


def run(paths, process, dry_run, done):
  """process(path, dry_run) for each path, reporting the errors; return the exit code."""
  failed = 0
  for path in paths:
    try:
      process(path, dry_run)
    except (FormError, OSError, subprocess.CalledProcessError) as error:
      failed += 1
      message = str(error).replace("\n", "\n      ")
      print(f"error {rel(path)}: nothing changed\n      {message}")
  if not dry_run and len(paths) > failed:
    print(f"\n{done}")
  return 1 if failed else 0


def archive_from(form_path, inbox, added, extra=()):
  """After adding a record: move its folder (if it is a folder of the inbox), or its form and the
  `extra` files that sit in the inbox, to added/. Forms from elsewhere stay where they are."""
  folder = form_path.parent.resolve()
  if folder.parent == inbox.resolve():
    print(f"      moved {rel(folder)}/ to {rel(archive(folder, added))}/")
  elif folder == inbox.resolve():
    moved = [archive(form_path, added)]
    moved += [archive(p, added) for p in extra if p.parent.resolve() == folder and p.exists()]
    print(f"      moved {', '.join(p.name for p in moved)} to {rel(added)}/")


# ---------------------------------------------------------------- after adding

def archive(path, folder):
  """Move a file or folder into folder, without overwriting; return its new path."""
  folder.mkdir(parents=True, exist_ok=True)
  target, n = folder / path.name, 2
  while target.exists():
    target = folder / f"{path.stem}-{n}{path.suffix}"
    n += 1
  shutil.move(str(path), str(target))
  return target
