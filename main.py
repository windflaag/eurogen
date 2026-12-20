#!/usr/bin/env python3
import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

__version__ = "1.1.0"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONFIG = 3
EXIT_DEPENDENCY = 4
EXIT_ATTACHMENT = 5
EXIT_COMPILATION = 6
EXIT_IO = 7

ATTACHMENTS_ENABLED = True

LANGUAGES = {
  "it": {"name": "italian", "codec": "it_IT"},
  "en": {"name": "english", "codec": "en_GB"},
  "fr": {"name": "french", "codec": "fr_FR"},
  "es": {"name": "spanish", "codec": "es_ES"},
  "de": {"name": "german", "codec": "de_DE"},
}
LANGUAGE_NAMES = {value["name"]: code for code, value in LANGUAGES.items()}

class EurogenError(Exception):
  exit_code = EXIT_ERROR
  code = "error"

  def __init__(self, message, errors=None):
    super().__init__(message)
    self.message = message
    self.errors = errors if errors is not None else [{"path": None, "message": message}]

class ConfigError(EurogenError):
  exit_code = EXIT_CONFIG
  code = "config_error"

class DependencyError(EurogenError):
  exit_code = EXIT_DEPENDENCY
  code = "dependency_error"

class AttachmentError(EurogenError):
  exit_code = EXIT_ATTACHMENT
  code = "attachment_error"

class CompileError(EurogenError):
  exit_code = EXIT_COMPILATION
  code = "compilation_error"

class OutputError(EurogenError):
  exit_code = EXIT_IO
  code = "output_error"

class Curler:
  build_dir = Path("build")
  offline = False
  downloaded = []

  @staticmethod
  def curlFile(url):
    parsed = urllib.parse.urlparse(url)
    filename = os.path.basename(parsed.path) or "attachment"
    build_dir = Path(Curler.build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)
    target = build_dir / filename
    if target.exists():
      if str(target) not in Curler.downloaded:
        Curler.downloaded.append(str(target))
      return str(target)
    if Curler.offline:
      raise AttachmentError(
        f"Offline mode: attachment is not cached: {url}",
        errors=[{"path": None, "message": f"Offline mode: attachment is not cached: {url}"}]
      )
    if parsed.scheme in ("http", "https"):
      try:
        request = urllib.request.Request(url, headers={"User-Agent": f"eurogen/{__version__}"})
        with urllib.request.urlopen(request, timeout=30) as response, open(target, "wb") as output:
          shutil.copyfileobj(response, output)
      except (OSError, urllib.error.URLError) as exc:
        try:
          target.unlink()
        except OSError:
          pass
        raise AttachmentError(
          f"Failed to download attachment {url}: {exc}",
          errors=[{"path": None, "message": f"Failed to download attachment {url}: {exc}"}]
        ) from exc
    else:
      source = Path(url)
      if not source.is_file():
        raise AttachmentError(
          f"Attachment not found: {url}",
          errors=[{"path": None, "message": f"Attachment not found: {url}"}]
        )
      shutil.copyfile(source, target)
    if str(target) not in Curler.downloaded:
      Curler.downloaded.append(str(target))
    return str(target)

class Console:
  @staticmethod
  def run(cmd):
    os.system(cmd)

class PosixCommander:
  @staticmethod
  def ls():
    return Console.run("ls")
    
  @staticmethod
  def clear():
    return Console.run("clear")

  @staticmethod
  def rm(files):
    return Console.run(f"rm {' '.join(files)}")

  @staticmethod
  def call(executable, args):
    return Console.run(f"{executable} {' '.join(args)}")

  @staticmethod
  def rename(old, new):
    return Console.run(f"mv {old} {new}")

class NTCommander:
  @staticmethod
  def ls():
    return Console.run("dir")
    
  @staticmethod
  def clear():
    return Console.run("cls")

  @staticmethod
  def rm(files):
    return Console.run(f"del {' '.join(files)}")

  @staticmethod
  def call(executable, args):
    return Console.run(f"{executable} {' '.join(args)}")

  @staticmethod
  def rename(old, new):
    return Console.run(f"rename {old} {new}")

class Interface:
  def __init__(self):
    if os.name == "posix":
      self.commander = PosixCommander
    elif os.name == "nt":
      self.commander = NTCommander
  
  def ls(self):
    return self.commander.ls()
  
  def clear(self):
    return self.commander.clear()
  
  def rm(self, files):
    return self.commander.rm(files)
  
  def rename(self, old, new):
    return self.commander.rename(old, new)
  
  def call(self, executable, args):
    return self.commander.call(executable, args)

LOCALE_STRINGS = {
  "it": {
    "sections": {
      "work": "Esperienze Lavorative",
      "education": "Istruzione e Formazione",
      "publications": "Pubblicazioni",
      "deliverables": "Manufatti",
      "skills": "Competenze",
      "passions": "Passioni",
      "dream": "Aspirazioni Professionali",
      "privacy": "Privacy",
      "copyright": "Copyright",
    },
    "link_prefix": "Vai a",
    "attachment": "Allegato",
    "present": "Presente",
    "tech_skills": "Competenze Tecniche",
    "patent_issuer": "Emittente",
    "patent_issued": "Rilasciato",
    "patent_expiry": "Scadenza",
    "certificate_exam_number": "Numero Esame",
    "certificate_score": "Punteggio",
    "privacy_text": "Autorizzo il trattamento dei miei dati personali presenti nel CV ai sensi dell’art. 13 d. lgs. 30 giugno 2003 n. 196 - \"Codice in materia di protezione dei dati personali\" e dell’art. 13 GDPR 679/16 - \"Regolamento europeo sulla protezione dei dati personale\"",
    "copyright_text": "Questo documento \\`e stato generato automaticamente con il software \\textit{eurogen} sviluppato da Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), rilasciato con licenza \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3}.",
  },
}

DEFAULT_SECTION_ORDER = [
  "work",
  "publications",
  "deliverables",
  "education",
  "skills",
  "passions",
  "dream",
  "privacy",
  "copyright",
]

PRESENT_SENTINELS = {
  "present", "current", "now", "ongoing", "n/a", "na", "none",
  "presente", "attuale", "actuel", "actual", "actualidad", "aktuell", "heute",
}

MONTH_NUMBERS = {
  "jan": 1, "january": 1, "gen": 1, "gennaio": 1, "janv": 1, "janvier": 1,
  "ene": 1, "enero": 1, "jän": 1, "januar": 1,
  "feb": 2, "february": 2, "febbraio": 2, "févr": 2, "février": 2,
  "febrero": 2, "februar": 2,
  "mar": 3, "march": 3, "marzo": 3, "mars": 3, "mär": 3, "märz": 3,
  "apr": 4, "april": 4, "aprile": 4, "avr": 4, "avril": 4, "abr": 4,
  "abril": 4,
  "may": 5, "mag": 5, "maggio": 5, "mai": 5, "mayo": 5,
  "jun": 6, "june": 6, "giu": 6, "giugno": 6, "juin": 6, "junio": 6,
  "juni": 6,
  "jul": 7, "july": 7, "lug": 7, "luglio": 7, "juil": 7, "juillet": 7,
  "julio": 7, "juli": 7,
  "aug": 8, "august": 8, "ago": 8, "agosto": 8, "août": 8, "aout": 8,
  "sep": 9, "sept": 9, "september": 9, "set": 9, "settembre": 9,
  "septembre": 9, "septiembre": 9,
  "oct": 10, "october": 10, "ott": 10, "ottobre": 10, "octobre": 10,
  "octubre": 10, "okt": 10, "oktober": 10,
  "nov": 11, "november": 11, "novembre": 11, "noviembre": 11,
  "dec": 12, "december": 12, "dic": 12, "dicembre": 12, "déc": 12,
  "décembre": 12, "diciembre": 12, "dez": 12, "dezember": 12,
}

LATEX_ESCAPE_MAP = {
  "\\": "\\textbackslash{}",
  "{": "\\{",
  "}": "\\}",
  "$": "\\$",
  "&": "\\&",
  "#": "\\#",
  "^": "\\textasciicircum{}",
  "_": "\\_",
  "~": "\\textasciitilde{}",
  "%": "\\%",
}

def get_locale(document_config):
  language = document_config.get("language", {})
  code = language.get("code") if isinstance(language, dict) else language
  return LOCALE_STRINGS.get(code, LOCALE_STRINGS["it"])

def escape_latex(value):
  return "".join(LATEX_ESCAPE_MAP.get(char, char) for char in str(value))

def escape_latex_url(url):
  sanitized = urllib.parse.quote(str(url), safe=":/?#@!&'()*+,;=-._~%")
  result = []
  for char in sanitized:
    if char in ("%", "#", "&", "_"):
      result.append("\\" + char)
    elif char == "~":
      result.append("\\string~")
    else:
      result.append(char)
  return "".join(result)

def escape_latex_path(path):
  return "\\detokenize{" + str(path) + "}"

def escape_contact_value(value, raw_underscore=True):
  result = []
  for char in str(value):
    if char in ("%", "#", "&", "$", "{", "}"):
      result.append("\\" + char)
    elif char == "_":
      result.append("_" if raw_underscore else "\\string_")
    elif char == "~":
      result.append("\\string~")
    elif char == "^":
      result.append("\\string^")
    elif char == "\\":
      result.append("\\textbackslash{}")
    else:
      result.append(char)
  return "".join(result)

def render_inline_markup(text):
  result = []
  index = 0
  length = len(text)
  while index < length:
    if text.startswith("**", index):
      end = text.find("**", index + 2)
      if end != -1:
        result.append("\\textbf{" + render_inline_markup(text[index + 2:end]) + "}")
        index = end + 2
        continue
    if text[index] == "*":
      end = text.find("*", index + 1)
      if end > index + 1:
        result.append("\\textit{" + render_inline_markup(text[index + 1:end]) + "}")
        index = end + 1
        continue
    result.append(escape_latex(text[index]))
    index += 1
  return "".join(result)

def document_raw_latex(document_config):
  return document_config.get("format") == "latex" or document_config.get("raw_latex") is True

def entry_raw_latex(document_config, entry_config):
  if entry_config.get("raw_latex") is True:
    return True
  if entry_config.get("format") == "latex":
    return True
  if entry_config.get("raw_latex") is False:
    return False
  if entry_config.get("format") == "plain":
    return False
  return document_raw_latex(document_config)

def render_text(value, raw_latex=False):
  if value is None:
    return ""
  text = str(value)
  if raw_latex:
    return text
  return render_inline_markup(text)

def is_present_end(value):
  if value is None:
    return True
  if isinstance(value, str):
    normalized = value.strip().lower()
    return normalized == "" or normalized in PRESENT_SENTINELS
  return False

def month_number(name):
  cleaned = name.strip().lower().rstrip(".")
  return MONTH_NUMBERS.get(cleaned)

def parse_date_sort_key(value):
  if value is None or not isinstance(value, str):
    return None
  text = value.strip()
  if not text:
    return None
  lowered = text.lower()
  if lowered in PRESENT_SENTINELS:
    return (9999, 12, 31)
  match = re.match(r"^(\d{4})(?:[-/.](\d{1,2})(?:[-/.](\d{1,2}))?)?$", text)
  if match:
    year = int(match.group(1))
    month = int(match.group(2)) if match.group(2) else 0
    day = int(match.group(3)) if match.group(3) else 0
    if month > 12 or day > 31:
      return None
    return (year, month, day)
  match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", text)
  if match:
    day = int(match.group(1))
    month = int(match.group(2))
    year = int(match.group(3))
    if month <= 12 and day <= 31:
      return (year, month, day)
    return None
  match = re.match(r"^([A-Za-zÀ-ÿ.]+)\s+(\d{4})$", text)
  if match:
    month = month_number(match.group(1))
    if month is not None:
      return (int(match.group(2)), month, 0)
    return None
  match = re.match(r"^(\d{1,2})\s+([A-Za-zÀ-ÿ.]+)\s+(\d{4})$", text)
  if match:
    month = month_number(match.group(2))
    day = int(match.group(1))
    if month is not None and day <= 31:
      return (int(match.group(3)), month, day)
    return None
  match = re.match(r"^([A-Za-zÀ-ÿ.]+)\s+(\d{1,2}),?\s+(\d{4})$", text)
  if match:
    month = month_number(match.group(1))
    day = int(match.group(2))
    if month is not None and day <= 31:
      return (int(match.group(3)), month, day)
  return None

def sort_entries(entries, date_field, direction):
  if direction not in ("asc", "desc"):
    return list(entries)
  parsed = [
    (parse_date_sort_key(entry.get(date_field)), index, entry)
    for index, entry in enumerate(entries)
  ]
  if direction == "asc":
    parsed.sort(key=lambda item: (
      item[0] is None,
      item[0] or (0, 0, 0),
      item[1]
    ))
  else:
    def descending_key(item):
      key = item[0]
      if key is None:
        return (1, 0, 0, 0, item[1])
      return (0, -key[0], -key[1], -key[2], item[1])
    parsed.sort(key=descending_key)
  return [entry for _, _, entry in parsed]

def resolve_section_order(document_config):
  specified_sections = document_config.get("sections")
  if isinstance(specified_sections, list):
    included = set(specified_sections)
  else:
    included = set(DEFAULT_SECTION_ORDER)
  hidden = document_config.get("hidden_sections")
  if isinstance(hidden, list):
    included -= set(hidden)
  order = []
  section_order = document_config.get("section_order")
  if isinstance(section_order, list):
    for key in section_order:
      if key in included and key not in order:
        order.append(key)
  for key in DEFAULT_SECTION_ORDER:
    if key in included and key not in order:
      order.append(key)
  return order

class CVBibliography:
  def __init__(self, config, document_config, base_dir=None):
    self.config = config
    self.raw_latex = document_raw_latex(document_config)
    self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()

  def _profile_link(self, value, prefix):
    value = str(value)
    if "://" in value or value.startswith("www."):
      return value
    if value.startswith(prefix + "/"):
      return value
    return prefix + "/" + value.lstrip("/")

  def compile(self, short: bool):
    config = self.config
    def text(value):
      return render_text(value, self.raw_latex)
    lines = [
      "\\ecvname{\\textbf{" + text(config.get("title", "")) + "} " + text(config.get("surname", "")) + " " + text(config.get("name", "")) + "}",
    ]
    if config.get("address"):
      lines.append("\\ecvaddress{" + text(config["address"]) + "}")
    if config.get("mobile"):
      lines.append("\\ecvmobile{" + text(config["mobile"]) + "}")
    if config.get("email"):
      lines.append("\\ecvemail{" + escape_contact_value(config["email"], raw_underscore=False) + "}")
    if config.get("homepage"):
      lines.append("\\ecvhomepage{" + escape_contact_value(config["homepage"]) + "}")
    if config.get("git"):
      value = self._profile_link(config["git"], "github.com")
      lines.append("\\ecvgithubpage{" + escape_contact_value(value) + "}")
    if config.get("linkedin"):
      value = self._profile_link(config["linkedin"], "linkedin.com/in")
      lines.append("\\ecvlinkedinpage{" + escape_contact_value(value) + "}")
    if config.get("orcid"):
      lines.append("\\ecvorcid{" + text(config["orcid"]) + "}")
    if config.get("nationality"):
      lines.append("\\ecvnationality{" + text(config["nationality"]) + "}")
    if config.get("photo"):
      photo = config["photo"]
      if urllib.parse.urlparse(photo).scheme in ("http", "https"):
        photo_path = Curler.curlFile(photo)
      else:
        photo_path = Path(photo)
        if not photo_path.is_absolute():
          photo_path = self.base_dir / photo_path
        if not photo_path.is_file():
          raise AttachmentError(
            f"Profile photo not found: {photo_path}",
            errors=[{"path": "bibliography.photo", "message": f"photo file not found: {photo_path}"}]
          )
      lines.append("\\ecvpicture[width=3.8cm]{" + escape_latex_path(photo_path) + "}")
    return "\n".join(lines)

class CVImport:
  def __init__(self, config):
    self.name = config["name"]
    self.codec = config["codec"]

  def compile(self, short: bool):
    return "\n".join([
      "% !TEX encoding = UTF-8",
      "% !TEX program = pdflatex",
      "% !TEX spellcheck = " + str(self.codec).replace("\n", " "),
      "\\documentclass[" + self.name + ",a4paper]{europasscv}",
      "\\usepackage[" + self.name + "]{babel}"
    ])

class CVPersonalInfo:
  def __init__(self):
    pass

  def compile(self, short: bool):
    return "\\ecvpersonalinfo"

class CVEntry:
  def __init__(self, document_config, kind, config, labels):
    self.document = document_config
    self.kind = kind
    self.config = config
    self.labels = labels
    self.raw_latex = entry_raw_latex(document_config, config)

  def text(self, value):
    return render_text(value, self.raw_latex)

  def _period(self):
    if self.kind in ("work", "education"):
      start = self.text(self.config.get("start", ""))
      end_value = self.config.get("end")
      end = self.labels["present"] if is_present_end(end_value) else self.text(end_value)
      return start + "--" + end
    return self.text(self.config.get("year", ""))

  def compile(self, short: bool):
    if short and self.config.get("minor"):
      return ""
    lines = [
      "\\ecvtitle{" + self._period() + "}{" + self.text(self.config.get("title", "")) + "}"
    ]
    for field in self.config.get("fields", []):
      lines.append("\\ecvitem{}{" + self.text(field) + "}")
    bullets = self.config.get("bullets", [])
    if bullets:
      lines.append("\\ecvitem{}{")
      lines.append("\\begin{ecvitemize}")
      for bullet in bullets:
        lines.append("\\item " + self.text(bullet))
      lines.append("\\end{ecvitemize}")
      lines.append("}")
    if not short:
      for label, target in self.config.get("urls", {}).items():
        lines.append(
          "\\ecvitem{}{\\href{" + escape_latex_url(target) + "}{" +
          self.labels["link_prefix"] + " " + self.text(label) + ": " +
          escape_latex(target) + "}}"
        )
    if ATTACHMENTS_ENABLED:
      for label, target in self.config.get("attachments", {}).items():
        lines.append(
          "\\ecvitem{}{" + self.labels["attachment"] + ": " + self.text(label) + "}"
        )
        downloaded = Curler.curlFile(target)
        lines.append(
          "\\ecvitem{}{\\includegraphics[width=12cm]{" + escape_latex_path(downloaded) + "}}"
        )
    return "\n".join(lines)

class CVEntryList:
  def __init__(self, document_config, kind, entries, labels):
    self.document = document_config
    self.kind = kind
    self.labels = labels
    date_field = "start" if kind in ("work", "education") else "year"
    self.entries = sort_entries(entries, date_field, document_config.get("sort", "none"))

  def compile(self, short: bool):
    parts = [
      CVEntry(self.document, self.kind, entry, self.labels).compile(short)
      for entry in self.entries
    ]
    return "\n".join(part for part in parts if part)

class CVSection:
  def __init__(self, key, title, body):
    self.key = key
    self.title = title
    self.body = body

  def compile(self, short: bool):
    content = self.body.compile(short) if self.body is not None else ""
    if not content.strip():
      return ""
    return "\\ecvsection{" + self.title + "}\n" + content

class CVTextBlock:
  def __init__(self, document_config, config):
    self.config = config
    self.raw_latex = entry_raw_latex(document_config, config)

  def compile(self, short: bool):
    if short and self.config.get("minor"):
      return ""
    return "\\ecvitem{}{" + render_text(self.config.get("text", ""), self.raw_latex) + "}"

class CVStaticBlock:
  def __init__(self, content):
    self.content = content

  def compile(self, short: bool):
    return "\\ecvitem{}{" + self.content + "}"

class CVLanguageSkill:
  def __init__(self, config, document_config):
    self.mothertongue = config["mothertongue"]
    self.langs = config["langs"]
    self.raw_latex = document_raw_latex(document_config)

  def compile(self, short: bool):
    def text(value):
      return render_text(value, self.raw_latex)
    parts = [
      "\\ecvmothertongue{" + text(self.mothertongue) + "}",
      "\\ecvlanguageheader"
    ]
    for index, lang in enumerate(self.langs):
      command = "\\ecvlastlanguage" if index == len(self.langs) - 1 else "\\ecvlanguage"
      levels = "}{".join(text(level) for level in lang["levels"])
      parts.append(command + "{" + text(lang["name"]) + "}{" + levels + "}")
      certificate = lang.get("certificate")
      if isinstance(certificate, dict):
        parts.append(
          "\\ecvlanguagecertificate{\\href{" +
          escape_latex_url(certificate["url"]) + "}{" +
          text(certificate.get("issuer", "")) + "}}"
        )
    parts.append("\\ecvlanguagefooter")
    return "\n".join(parts)

class CVDigitalSkills:
  def __init__(self, config):
    self.levels = config["levels"]

  def compile(self, short: bool):
    return "\\ecvdigitalcompetence{" + "}{".join([f"\\ecv{level}" for level in self.levels]) + "}"

class CVTechSkills:
  def __init__(self, config, document_config, labels):
    self.skills = config
    self.raw_latex = document_raw_latex(document_config)
    self.labels = labels

  def compile(self, short: bool):
    lines = [
      "\\ecvblueitem{" + self.labels["tech_skills"] + "}{",
      "\\begin{ecvitemize}"
    ]
    for skill_name, skill_set in self.skills.items():
      lines.append(
        "\\item \\textbf{" + render_text(skill_name, self.raw_latex) + "}: " +
        ", ".join(render_text(value, self.raw_latex) for value in skill_set)
      )
    lines.extend(["\\end{ecvitemize}", "}"])
    return "\n".join(lines)

class CVPatentSkills:
  def __init__(self, config, document_config, labels):
    self.config = config
    self.raw_latex = entry_raw_latex(document_config, config)
    self.labels = labels

  def compile(self, short: bool):
    if short and self.config.get("minor"):
      return ""
    def text(key):
      return render_text(self.config.get(key, ""), self.raw_latex)
    lines = [
      "\\ecvblueitem{" + text("title") + "}{",
      "\\begin{ecvitemize}",
      "\\item " + self.labels["patent_issuer"] + ": " + text("issuer"),
      "\\item " + self.labels["patent_issued"] + ": " + text("start"),
      "\\item " + self.labels["patent_expiry"] + ": " + text("end"),
    ]
    for bullet in self.config.get("bullets", []):
      lines.append("\\item " + text(bullet))
    lines.extend(["\\end{ecvitemize}", "}"])
    return "\n".join(lines)

class CVCertificationSkills:
  def __init__(self, config, document_config, labels):
    self.config = config
    self.raw_latex = entry_raw_latex(document_config, config)
    self.labels = labels

  def compile(self, short: bool):
    if short and self.config.get("minor"):
      return ""
    def text(key):
      return render_text(self.config.get(key, ""), self.raw_latex)
    lines = [
      "\\ecvblueitem{" + text("title") + "}{",
      "\\begin{ecvitemize}",
      "\\item " + text("name"),
      "\\item " + self.labels["certificate_exam_number"] + ": " + text("number"),
      "\\item " + self.labels["certificate_score"] + ": " + text("score"),
    ]
    for bullet in self.config.get("bullets", []):
      lines.append("\\item " + text(bullet))
    lines.extend(["\\end{ecvitemize}", "}"])
    return "\n".join(lines)

class CVSkills:
  def __init__(self, config, document_config, labels):
    self.skills = [
      CVLanguageSkill(config["language"], document_config),
      CVDigitalSkills(config["digital"]),
      CVTechSkills(config["tech"], document_config, labels)
    ] + [
      CVPatentSkills(cert, document_config, labels) for cert in config["patents"]
    ] + [
      CVCertificationSkills(cert, document_config, labels) for cert in config["certificates"]
    ]

  def compile(self, short: bool):
    return "\n".join(
      part for part in (skill.compile(short) for skill in self.skills) if part
    )

class CVDocument:
  def __init__(self, config, base_dir=None):
    self.config = config
    self.labels = get_locale(config)
    self.preamble = [
      CVImport(config["language"]),
      CVBibliography(config["bibliography"], config, base_dir=base_dir)
    ]
    self.page = self._build_page()

  def _build_page(self):
    config = self.config
    labels = self.labels
    section_titles = labels["sections"]
    sections = {}
    for kind, key in (
      ("work", "work"),
      ("publications", "publications"),
      ("deliverables", "deliverables"),
      ("education", "education"),
    ):
      if key in config:
        sections[key] = CVSection(
          key,
          section_titles[key],
          CVEntryList(config, kind, config.get(key, []), labels)
        )
    if "skills" in config:
      sections["skills"] = CVSection(
        "skills",
        section_titles["skills"],
        CVSkills(config["skills"], config, labels)
      )
    for key in ("passions", "dream"):
      if key in config:
        sections[key] = CVSection(
          key,
          section_titles[key],
          CVTextBlock(config, config[key])
        )
    sections["privacy"] = CVSection(
      "privacy",
      section_titles["privacy"],
      CVStaticBlock(labels["privacy_text"])
    )
    sections["copyright"] = CVSection(
      "copyright",
      section_titles["copyright"],
      CVStaticBlock(labels["copyright_text"])
    )
    page = [CVPersonalInfo()]
    for key in resolve_section_order(config):
      if key in sections:
        page.append(sections[key])
    return page

  def compile(self, short: bool):
    text = "\n".join([_.compile(short) for _ in self.preamble])

    text += "\n" + "\n".join([
      "\\begin{document}",
      "\\begin{europasscv}"
    ])

    rendered = [section.compile(short) for section in self.page]
    text += "\n" + "\n".join(part for part in rendered if part)

    text += "\n" + "\n".join([
      "\\end{europasscv}",
      "\\end{document}"
    ])

    return text

class Curriculum:
  def __init__(self, output = "cv.pdf"):
    self.output = output
    self.info = []
    
  def compile(self, short: bool, tex_path: Path = Path("cv.tex")):
    path = Path(tex_path)
    try:
      path.parent.mkdir(parents=True, exist_ok=True)
      text = ""
      for info in self.info:
        text += f"\n{info.compile(short)}\n"
      with open(path, "w", encoding="utf-8") as file:
        file.write(text)
    except OSError as exc:
      raise OutputError(
        f"Failed to write LaTeX output {path}: {exc}",
        errors=[{"path": None, "message": f"Failed to write LaTeX output {path}: {exc}"}]
      ) from exc
  
  def addInfo(self, info):
    self.info.append(info)
  
  def build(self, build_dir, tex_name, output, engine, engine_path, verbose=False):
    build_dir = Path(build_dir)
    output = Path(output)
    if engine == "pdflatex":
      command = [engine_path, "-interaction=nonstopmode", "-halt-on-error", tex_name]
    elif engine == "tectonic":
      command = [engine_path, "--outdir", str(build_dir), tex_name]
    else:
      raise DependencyError(
        f"Unsupported TeX engine: {engine}",
        errors=[{"path": None, "message": f"Unsupported TeX engine: {engine}"}]
      )
    if verbose:
      print(f"[eurogen] running: {' '.join(command)} (cwd={build_dir})", file=sys.stderr)
    try:
      completed = subprocess.run(
        command,
        cwd=str(build_dir),
        capture_output=True,
        text=True,
        timeout=300
      )
    except subprocess.TimeoutExpired as exc:
      raise CompileError(
        "TeX engine timed out after 300 seconds",
        errors=[{"path": None, "message": "TeX engine timed out after 300 seconds"}]
      ) from exc
    except OSError as exc:
      raise DependencyError(
        f"Failed to start {engine}: {exc}",
        errors=[{"path": None, "message": f"Failed to start {engine}: {exc}"}]
      ) from exc
    if verbose:
      if completed.stdout:
        print(completed.stdout, file=sys.stderr, end="" if completed.stdout.endswith("\n") else "\n")
      if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="" if completed.stderr.endswith("\n") else "\n")
    if completed.returncode != 0:
      parts = []
      stderr = (completed.stderr or "").strip()
      if stderr:
        parts.append(stderr)
      log_path = build_dir / (Path(tex_name).stem + ".log")
      if log_path.is_file():
        try:
          log_tail = log_path.read_text(encoding="utf-8", errors="replace")[-4000:].strip()
          if log_tail:
            parts.append(log_tail)
        except OSError:
          pass
      if not parts and completed.stdout:
        parts.append(completed.stdout.strip()[-4000:])
      detail = "\n".join(parts) or f"{engine} exited with code {completed.returncode}"
      raise CompileError(
        "LaTeX compilation failed",
        errors=[{"path": None, "message": detail}]
      )
    produced = build_dir / (Path(tex_name).stem + ".pdf")
    if not produced.is_file():
      raise CompileError(
        "LaTeX compilation did not produce a PDF",
        errors=[{"path": None, "message": f"Expected output not found: {produced}"}]
      )
    atomic_copy(produced, output)
    return produced

def ensure_parent(path):
  path = Path(path)
  try:
    path.parent.mkdir(parents=True, exist_ok=True)
  except OSError as exc:
    raise OutputError(
      f"Cannot create output directory {path.parent}: {exc}",
      errors=[{"path": None, "message": f"Cannot create output directory {path.parent}: {exc}"}]
    ) from exc

def atomic_copy(source, destination):
  source = Path(source)
  destination = Path(destination)
  ensure_parent(destination)
  if destination.exists() and destination.is_dir():
    raise OutputError(
      f"Output path is a directory: {destination}",
      errors=[{"path": None, "message": f"Output path is a directory: {destination}"}]
    )
  try:
    if destination.exists() and source.resolve() == destination.resolve():
      return
  except OSError:
    pass
  fd, tmp_name = tempfile.mkstemp(prefix=f".{destination.name}.", dir=str(destination.parent))
  os.close(fd)
  try:
    shutil.copyfile(source, tmp_name)
    current_umask = os.umask(0)
    os.umask(current_umask)
    os.chmod(tmp_name, 0o666 & ~current_umask)
    os.replace(tmp_name, destination)
  except OSError as exc:
    try:
      os.unlink(tmp_name)
    except OSError:
      pass
    raise OutputError(
      f"Failed to write output {destination}: {exc}",
      errors=[{"path": None, "message": f"Failed to write output {destination}: {exc}"}]
    ) from exc

class BuildWorkspace:
  def __init__(self, explicit):
    self._temp = None
    if explicit:
      path = Path(explicit)
      try:
        path.mkdir(parents=True, exist_ok=True)
      except OSError as exc:
        raise OutputError(
          f"Cannot create build directory {path}: {exc}",
          errors=[{"path": None, "message": f"Cannot create build directory {path}: {exc}"}]
        ) from exc
      if not path.is_dir():
        raise OutputError(
          f"Build path is not a directory: {path}",
          errors=[{"path": None, "message": f"Build path is not a directory: {path}"}]
        )
      self.path = path.resolve()
    else:
      try:
        self._temp = tempfile.TemporaryDirectory(prefix="eurogen-")
      except OSError as exc:
        raise OutputError(
          f"Cannot create temporary build directory: {exc}",
          errors=[{"path": None, "message": f"Cannot create temporary build directory: {exc}"}]
        ) from exc
      self.path = Path(self._temp.name)

  def cleanup(self):
    if self._temp is not None:
      self._temp.cleanup()

def resolve_engine(requested):
  if requested == "auto":
    for candidate in ("pdflatex", "tectonic"):
      path = shutil.which(candidate)
      if path:
        return candidate, path
    raise DependencyError(
      "No TeX engine found; install pdflatex or tectonic on PATH",
      errors=[{"path": None, "message": "No TeX engine found; install pdflatex or tectonic on PATH"}]
    )
  path = shutil.which(requested)
  if not path:
    raise DependencyError(
      f"TeX engine not found on PATH: {requested}",
      errors=[{"path": None, "message": f"TeX engine not found on PATH: {requested}"}]
    )
  return requested, path

def load_config(path):
  path = Path(path)
  try:
    with open(path, "r", encoding="utf-8") as file:
      data = json.load(file)
  except OSError as exc:
    raise ConfigError(
      f"Cannot read config {path}: {exc}",
      errors=[{"path": "$", "message": f"Cannot read config {path}: {exc}"}]
    ) from exc
  except json.JSONDecodeError as exc:
    raise ConfigError(
      f"Invalid JSON in {path}: {exc.msg} (line {exc.lineno}, column {exc.colno})",
      errors=[{"path": "$", "message": f"Invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"}]
    ) from exc
  return data

def resolve_language_code(value):
  if not isinstance(value, str):
    return None
  if value in LANGUAGES:
    return value
  return LANGUAGE_NAMES.get(value)

def extract_language_code(value):
  if isinstance(value, str):
    return value if value in LANGUAGES else None
  if isinstance(value, dict):
    if "code" in value:
      code = value.get("code")
      if isinstance(code, str) and code in LANGUAGES:
        return code
    name = value.get("name")
    if isinstance(name, str):
      return LANGUAGE_NAMES.get(name)
  return None

def validate_language_value(value, path, errors, warnings):
  base_path = path or "language"
  def add(message, suffix=None):
    target = f"{base_path}.{suffix}" if suffix else base_path
    errors.append({"path": target, "message": message})
  if isinstance(value, str):
    if value not in LANGUAGES:
      add(f"unsupported language {value!r}; expected one of it, en, fr, es, de")
    return
  if isinstance(value, dict):
    allowed = {"code", "name", "codec"}
    for key in value:
      if key not in allowed:
        warnings.append({"path": f"{base_path}.{key}", "message": "unknown field"})
    if "code" in value:
      code = value.get("code")
      if not isinstance(code, str) or code not in LANGUAGES:
        add("expected one of it, en, fr, es, de", "code")
    if "name" in value:
      name = value.get("name")
      if not isinstance(name, str) or name not in LANGUAGE_NAMES:
        add("expected one of italian, english, french, spanish, german", "name")
    if "codec" in value:
      codec = value.get("codec")
      if not isinstance(codec, str) or not codec:
        add("expected a non-empty string", "codec")
    if "code" not in value and "name" not in value:
      add("object must include 'code' or 'name'")
    return
  add("expected a language code string or an object with code/name/codec")

def normalize_language(raw_language):
  code = extract_language_code(raw_language)
  if code is None:
    raise ConfigError(
      "Unsupported language configuration",
      errors=[{"path": "language", "message": "language must identify one of it, en, fr, es, de"}]
    )
  normalized = dict(LANGUAGES[code])
  normalized["code"] = code
  if isinstance(raw_language, dict):
    if isinstance(raw_language.get("codec"), str) and raw_language["codec"]:
      normalized["codec"] = raw_language["codec"]
    if isinstance(raw_language.get("name"), str) and raw_language["name"] in LANGUAGE_NAMES:
      normalized["name"] = raw_language["name"]
  return code, normalized

def resolve_profile(config, profile_name):
  if not profile_name:
    return {}, []
  profiles = config.get("profiles")
  if not isinstance(profiles, dict) or profile_name not in profiles:
    raise ConfigError(
      f"Profile is not defined: {profile_name}",
      errors=[{"path": f"profiles.{profile_name}", "message": f"profile {profile_name!r} is not defined in config"}]
    )
  profile = profiles[profile_name]
  if not isinstance(profile, dict):
    raise ConfigError(
      f"Invalid profile: {profile_name}",
      errors=[{"path": f"profiles.{profile_name}", "message": "profile must be an object"}]
    )
  supported_now = {"language", "short"}
  later_keys = {"include_tags", "exclude_tags", "hidden_sections", "section_order", "attachments"}
  warnings = [
    {
      "path": f"profiles.{profile_name}.{key}",
      "message": f"profile key {key!r} is not applied yet"
    }
    for key in profile if key in later_keys and key not in supported_now
  ]
  return profile, warnings

DIGITAL_LEVELS = ["Basic", "Independent", "Proficient"]
SECTION_KEYS = [
  "work",
  "education",
  "publications",
  "deliverables",
  "skills",
  "passions",
  "dream",
  "privacy",
  "copyright",
]

def _string_list_schema(default=None, non_empty=False, enum=None, unique=False, description=None):
  items = {"type": "string"}
  if non_empty:
    items["non_empty"] = True
  if enum is not None:
    items["enum"] = list(enum)
  schema = {"type": "array", "items": items}
  if default is not None:
    schema["default"] = default
  if unique:
    schema["unique_items"] = True
  if description is not None:
    schema["description"] = description
  return schema

def _common_entry_properties():
  return {
    "fields": _string_list_schema(default=[], description="Paragraph strings rendered as separate Europass items."),
    "bullets": _string_list_schema(default=[], description="Strings rendered as an ecvitemize bullet list."),
    "urls": {
      "type": "url_map",
      "default": {},
      "description": "Map of display label to URL target. Scheme-less targets get https://."
    },
    "attachments": {
      "type": "attachment_map",
      "default": {},
      "description": "Map of display label to attachment URL or local path."
    },
    "minor": {"type": "boolean", "default": False, "description": "Hidden when --short is used."},
    "tags": _string_list_schema(default=[], non_empty=True, description="Tags for profile filtering."),
    "format": {"type": "string", "enum": ["plain", "latex"], "description": "Field text format for this entry."},
    "raw_latex": {"type": "boolean", "description": "Opt in to raw LaTeX text for this entry."}
  }

def _work_entry_schema():
  properties = {
    "start": {"type": "string", "non_empty": True},
    "end": {
      "type": "string",
      "description": "End date; omit or use present/N/A for an ongoing entry."
    },
    "title": {"type": "string", "non_empty": True},
  }
  properties.update(_common_entry_properties())
  return {"type": "object", "required": ["start", "title"], "properties": properties}

def _year_entry_schema():
  properties = {
    "year": {"type": "string", "non_empty": True},
    "title": {"type": "string", "non_empty": True},
  }
  properties.update(_common_entry_properties())
  return {"type": "object", "required": ["year", "title"], "properties": properties}

def _profile_schema():
  return {
    "type": "object",
    "properties": {
      "language": {"type": "language", "description": "Optional language override for this profile."},
      "short": {"type": "boolean", "description": "Hide entries marked minor."},
      "include_tags": _string_list_schema(non_empty=True),
      "exclude_tags": _string_list_schema(non_empty=True),
      "hidden_sections": _string_list_schema(enum=SECTION_KEYS, unique=True),
      "section_order": _string_list_schema(enum=SECTION_KEYS, unique=True),
      "attachments": {"type": "boolean"}
    }
  }

def _skills_schema():
  return {
    "type": "object",
    "required": ["language", "digital", "tech", "patents", "certificates"],
    "properties": {
      "language": {
        "type": "object",
        "required": ["mothertongue", "langs"],
        "properties": {
          "mothertongue": {"type": "string", "non_empty": True},
          "langs": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["name", "levels", "certificate"],
              "properties": {
                "name": {"type": "string", "non_empty": True},
                "levels": {
                  "type": "array",
                  "items": {"type": "string", "non_empty": True},
                  "min_items": 5,
                  "max_items": 5
                },
                "certificate": {
                  "type": "object",
                  "required": ["issuer", "url"],
                  "properties": {
                    "issuer": {"type": "string", "non_empty": True},
                    "url": {"type": "url"}
                  }
                }
              }
            }
          }
        }
      },
      "digital": {
        "type": "object",
        "required": ["levels"],
        "properties": {
          "levels": {"type": "digital_levels"}
        }
      },
      "tech": {
        "type": "object",
        "additional_properties": {"type": "array", "items": {"type": "string"}}
      },
      "patents": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["title", "issuer", "start", "end"],
          "properties": {
            "title": {"type": "string", "non_empty": True},
            "issuer": {"type": "string", "non_empty": True},
            "start": {"type": "string", "non_empty": True},
            "end": {"type": "string", "non_empty": True},
            "minor": {"type": "boolean", "default": False},
            "tags": _string_list_schema(default=[], non_empty=True),
            "bullets": _string_list_schema(default=[], description="Strings rendered as extra ecvitemize bullets."),
            "format": {"type": "string", "enum": ["plain", "latex"]},
            "raw_latex": {"type": "boolean"}
          }
        }
      },
      "certificates": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["title", "name", "number", "score"],
          "properties": {
            "title": {"type": "string", "non_empty": True},
            "name": {"type": "string", "non_empty": True},
            "number": {"type": "string", "non_empty": True},
            "score": {"type": "string", "non_empty": True},
            "minor": {"type": "boolean", "default": False},
            "tags": _string_list_schema(default=[], non_empty=True),
            "bullets": _string_list_schema(default=[], description="Strings rendered as extra ecvitemize bullets."),
            "format": {"type": "string", "enum": ["plain", "latex"]},
            "raw_latex": {"type": "boolean"}
          }
        }
      }
    }
  }

def _section_text_schema():
  return {
    "type": "object",
    "required": ["text"],
    "properties": {
      "text": {"type": "string"},
      "minor": {"type": "boolean", "default": False},
      "tags": _string_list_schema(default=[], non_empty=True),
      "format": {"type": "string", "enum": ["plain", "latex"]},
      "raw_latex": {"type": "boolean"}
    }
  }

BOOKKEEPING_FIELDS = ("title", "name", "surname", "abbrv", "address", "email", "git", "linkedin", "gender", "nationality")
OPTIONAL_BIBLIOGRAPHY_FIELDS = (
  ("mobile", "Mobile phone number."),
  ("homepage", "Personal or professional website URL."),
  ("orcid", "ORCID identifier or URL."),
  ("photo", "Profile photo URL or local path."),
)

def _bibliography_schema():
  properties = {key: {"type": "string"} for key in BOOKKEEPING_FIELDS}
  for key, description in OPTIONAL_BIBLIOGRAPHY_FIELDS:
    field = {"type": "string", "description": description}
    if key == "photo":
      field["non_empty"] = True
    properties[key] = field
  return {
    "type": "object",
    "required": list(BOOKKEEPING_FIELDS),
    "properties": properties
  }

CONFIG_SCHEMA = {
  "type": "object",
  "required": ["language", "bibliography", "work", "publications", "deliverables", "education", "skills", "passions", "dream"],
  "properties": {
    "language": {
      "type": "language",
      "description": "Language code (it, en, fr, es, de) or object with code/name/codec."
    },
    "bibliography": _bibliography_schema(),
    "work": {"type": "array", "items": _work_entry_schema()},
    "education": {"type": "array", "items": _work_entry_schema()},
    "publications": {"type": "array", "items": _year_entry_schema()},
    "deliverables": {"type": "array", "items": _year_entry_schema()},
    "skills": _skills_schema(),
    "passions": _section_text_schema(),
    "dream": _section_text_schema(),
    "format": {
      "type": "string",
      "enum": ["plain", "latex"],
      "default": "plain",
      "description": "Default field text format. Default is plain."
    },
    "raw_latex": {
      "type": "boolean",
      "default": False,
      "description": "Opt in to raw LaTeX text at document level."
    },
    "sections": _string_list_schema(
      enum=SECTION_KEYS,
      unique=True,
      description="Sections to render. Default is all sections."
    ),
    "hidden_sections": _string_list_schema(
      enum=SECTION_KEYS,
      unique=True,
      description="Sections to omit."
    ),
    "section_order": _string_list_schema(
      enum=SECTION_KEYS,
      unique=True,
      description="Preferred section order; unspecified sections follow in default order."
    ),
    "sort": {
      "type": "string",
      "enum": ["none", "asc", "desc"],
      "default": "none",
      "description": "Sort dated entries by start/year; none preserves JSON order."
    },
    "profiles": {
      "type": "object",
      "additional_properties": _profile_schema(),
      "description": "Named config variants selectable with --profile."
    }
  }
}

def _child_path(base, key):
  return f"{base}.{key}" if base else str(key)

def _index_path(base, index):
  return f"{base}[{index}]" if base else f"[{index}]"

def validate_url_value(value, path, errors):
  target = path or "$"
  if not isinstance(value, str) or not value.strip():
    errors.append({"path": target, "message": "expected a non-empty URL string"})
    return
  if any(character.isspace() for character in value):
    errors.append({"path": target, "message": "URL must not contain whitespace"})
    return
  candidate = value
  if not urllib.parse.urlparse(candidate).scheme:
    candidate = "https:" + candidate if candidate.startswith("//") else "https://" + candidate
  parsed = urllib.parse.urlparse(candidate)
  if parsed.scheme in ("http", "https", "ftp"):
    if not parsed.netloc:
      errors.append({"path": target, "message": "URL is missing a host"})
  elif parsed.scheme == "mailto":
    if not parsed.path:
      errors.append({"path": target, "message": "URL is missing an email address"})
  elif not parsed.scheme:
    errors.append({"path": target, "message": "URL must include a scheme or host"})

def normalize_url(value):
  value = value.strip()
  if value.startswith("//"):
    return "https:" + value
  if not urllib.parse.urlparse(value).scheme:
    return "https://" + value
  return value

def validate_value(schema, value, path, errors, warnings):
  node_type = schema.get("type")
  if node_type == "object":
    if not isinstance(value, dict):
      errors.append({"path": path or "$", "message": "expected object"})
      return
    properties = schema.get("properties", {})
    for key in schema.get("required", []):
      if key not in value:
        errors.append({"path": _child_path(path, key), "message": "missing required field"})
    for key, item in value.items():
      if key in properties:
        validate_value(properties[key], item, _child_path(path, key), errors, warnings)
      else:
        additional = schema.get("additional_properties")
        if additional is True:
          continue
        if isinstance(additional, dict):
          validate_value(additional, item, _child_path(path, key), errors, warnings)
        else:
          warnings.append({"path": _child_path(path, key), "message": "unknown field"})
    return
  if node_type == "array":
    if not isinstance(value, list):
      errors.append({"path": path or "$", "message": "expected array"})
      return
    min_items = schema.get("min_items")
    max_items = schema.get("max_items")
    if min_items is not None and max_items is not None and min_items == max_items:
      if len(value) != min_items:
        errors.append({"path": path or "$", "message": f"expected an array of exactly {min_items} items"})
    else:
      if min_items is not None and len(value) < min_items:
        errors.append({"path": path or "$", "message": f"expected at least {min_items} items"})
      if max_items is not None and len(value) > max_items:
        errors.append({"path": path or "$", "message": f"expected at most {max_items} items"})
    if schema.get("unique_items"):
      seen = set()
      for index, item in enumerate(value):
        if isinstance(item, str):
          if item in seen:
            errors.append({"path": _index_path(path, index), "message": f"duplicate value {item!r}"})
          seen.add(item)
    items = schema.get("items")
    if isinstance(items, dict):
      for index, item in enumerate(value):
        validate_value(items, item, _index_path(path, index), errors, warnings)
    return
  if node_type == "string":
    if not isinstance(value, str):
      errors.append({"path": path or "$", "message": "expected string"})
      return
    if schema.get("non_empty") and not value.strip():
      errors.append({"path": path or "$", "message": "expected a non-empty string"})
    enum = schema.get("enum")
    if enum is not None and value not in enum:
      errors.append({"path": path or "$", "message": f"expected one of {', '.join(enum)}"})
    return
  if node_type == "boolean":
    if not isinstance(value, bool):
      errors.append({"path": path or "$", "message": "expected boolean"})
    return
  if node_type == "language":
    validate_language_value(value, path, errors, warnings)
    return
  if node_type == "url_map":
    if not isinstance(value, dict):
      errors.append({"path": path or "$", "message": "expected object of label -> URL"})
      return
    for label, item in value.items():
      child = _child_path(path, label)
      if not isinstance(label, str) or not label.strip():
        errors.append({"path": child, "message": "label must be a non-empty string"})
      validate_url_value(item, child, errors)
    return
  if node_type == "attachment_map":
    if not isinstance(value, dict):
      errors.append({"path": path or "$", "message": "expected object of label -> URL or path"})
      return
    for label, item in value.items():
      child = _child_path(path, label)
      if not isinstance(label, str) or not label.strip():
        errors.append({"path": child, "message": "label must be a non-empty string"})
      if not isinstance(item, str) or not item.strip():
        errors.append({"path": child, "message": "expected a non-empty attachment URL or path"})
      elif urllib.parse.urlparse(item).scheme in ("http", "https"):
        validate_url_value(item, child, errors)
    return
  if node_type == "url":
    validate_url_value(value, path, errors)
    return
  if node_type == "digital_levels":
    if not isinstance(value, list):
      errors.append({"path": path or "$", "message": "expected array"})
      return
    if len(value) != 5:
      errors.append({"path": path or "$", "message": "expected an array of exactly 5 levels"})
    for index, item in enumerate(value):
      item_path = _index_path(path, index)
      if not isinstance(item, str):
        errors.append({"path": item_path, "message": "expected string"})
      elif item not in DIGITAL_LEVELS:
        errors.append({"path": item_path, "message": f"expected one of {', '.join(DIGITAL_LEVELS)}"})
    return
  errors.append({"path": path or "$", "message": f"unsupported schema type: {node_type}"})

def validate_config_schema(config):
  if not isinstance(config, dict):
    return [{"path": "$", "message": "configuration root must be a JSON object"}], []
  errors = []
  warnings = []
  validate_value(CONFIG_SCHEMA, config, "", errors, warnings)
  return errors, warnings

def apply_defaults(schema, value):
  node_type = schema.get("type")
  if node_type == "object" and isinstance(value, dict):
    properties = schema.get("properties", {})
    for key, child_schema in properties.items():
      if key not in value and "default" in child_schema:
        value[key] = copy.deepcopy(child_schema["default"])
      if key in value:
        apply_defaults(child_schema, value[key])
    additional = schema.get("additional_properties")
    if isinstance(additional, dict):
      for key, item in value.items():
        if key not in properties:
          apply_defaults(additional, item)
  elif node_type == "array" and isinstance(value, list):
    items = schema.get("items")
    if isinstance(items, dict):
      for item in value:
        apply_defaults(items, item)
  return value

def normalize_config(config):
  normalized = copy.deepcopy(config)
  apply_defaults(CONFIG_SCHEMA, normalized)
  _, language_config = normalize_language(normalized.get("language"))
  normalized["language"] = language_config
  for section in ("work", "education", "publications", "deliverables"):
    for entry in normalized.get(section, []):
      urls = entry.get("urls", {})
      entry["urls"] = {label: normalize_url(target) for label, target in urls.items()}
  skills = normalized.get("skills", {})
  language_skills = skills.get("language", {}) if isinstance(skills, dict) else {}
  for lang in language_skills.get("langs", []) if isinstance(language_skills, dict) else []:
    certificate = lang.get("certificate") if isinstance(lang, dict) else None
    if isinstance(certificate, dict) and isinstance(certificate.get("url"), str):
      certificate["url"] = normalize_url(certificate["url"])
  return normalized

def _to_json_schema(node):
  node_type = node.get("type")
  if node_type == "object":
    output = {"type": "object"}
    if "required" in node:
      output["required"] = list(node["required"])
    if "properties" in node:
      output["properties"] = {
        key: _to_json_schema(value) for key, value in node["properties"].items()
      }
    if "additional_properties" in node:
      additional = node["additional_properties"]
      output["additionalProperties"] = (
        additional if isinstance(additional, bool) else _to_json_schema(additional)
      )
  elif node_type == "array":
    output = {"type": "array"}
    if isinstance(node.get("items"), dict):
      output["items"] = _to_json_schema(node["items"])
    if "min_items" in node:
      output["minItems"] = node["min_items"]
    if "max_items" in node:
      output["maxItems"] = node["max_items"]
    if node.get("unique_items"):
      output["uniqueItems"] = True
  elif node_type == "string":
    output = {"type": "string"}
    if node.get("non_empty"):
      output["minLength"] = 1
    if "enum" in node:
      output["enum"] = list(node["enum"])
  elif node_type == "boolean":
    output = {"type": "boolean"}
  elif node_type == "language":
    output = {
      "oneOf": [
        {"type": "string", "enum": list(LANGUAGES.keys())},
        {
          "type": "object",
          "properties": {
            "code": {"type": "string", "enum": list(LANGUAGES.keys())},
            "name": {"type": "string", "enum": list(LANGUAGE_NAMES.keys())},
            "codec": {"type": "string", "minLength": 1}
          },
          "anyOf": [{"required": ["code"]}, {"required": ["name"]}]
        }
      ]
    }
  elif node_type == "url_map":
    output = {"type": "object", "additionalProperties": {"type": "string", "minLength": 1}}
  elif node_type == "attachment_map":
    output = {"type": "object", "additionalProperties": {"type": "string", "minLength": 1}}
  elif node_type == "url":
    output = {"type": "string", "minLength": 1}
  elif node_type == "digital_levels":
    output = {
      "type": "array",
      "minItems": 5,
      "maxItems": 5,
      "items": {"type": "string", "enum": list(DIGITAL_LEVELS)}
    }
  else:
    output = {}
  if "description" in node:
    output["description"] = node["description"]
  if "default" in node:
    output["default"] = copy.deepcopy(node["default"])
  return output

def build_schema():
  schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Eurogen CV configuration",
    "description": "Input configuration accepted by Eurogen. Unknown fields are reported as warnings; invalid values are errors."
  }
  schema.update(_to_json_schema(CONFIG_SCHEMA))
  return schema

def emit_json(payload):
  print(json.dumps(payload, indent=2, ensure_ascii=False))

def report_error(error, as_json):
  if as_json:
    emit_json({
      "ok": False,
      "error": {"code": error.code, "message": error.message},
      "errors": error.errors
    })
    return
  print(f"eurogen: error: {error.message}", file=sys.stderr)
  seen = set()
  for item in error.errors:
    path = item.get("path")
    message = item.get("message", "")
    if path in (None, "$") and message == error.message:
      continue
    line = f"{path}: {message}" if path not in (None, "$") else message
    if line in seen:
      continue
    seen.add(line)
    print(f"  {line}", file=sys.stderr)

def build_parser():
  parser = argparse.ArgumentParser(prog="eurogen", description="Europass CV Generator")
  parser.add_argument("--version", action="version", version=f"eurogen {__version__}")
  parser.add_argument("-s", "--short", action="store_true", default=None, help="Generate a SHORT version of the CV (hides entries marked 'minor')")
  parser.add_argument("-c", "--config", default="cv.json", metavar="PATH", help="Path to the input JSON config (default: cv.json)")
  parser.add_argument("-o", "--output", default=None, metavar="PATH", help="Path to the output PDF (default: cv.pdf)")
  tex_group = parser.add_mutually_exclusive_group()
  tex_group.add_argument("--tex", default=None, metavar="PATH", help="Path for the generated LaTeX file (default: output stem + .tex)")
  tex_group.add_argument("--no-tex", action="store_true", help="Do not keep a generated .tex file outside the build directory")
  parser.add_argument("-B", "--build-dir", default=None, metavar="PATH", help="Persistent build directory (default: temporary directory)")
  parser.add_argument("-l", "--language", choices=tuple(LANGUAGES.keys()), default=None, help="Override the document language")
  parser.add_argument("-p", "--profile", default=None, metavar="NAME", help="Apply a named profile from the config")
  parser.add_argument("--validate", "--check", dest="validate", action="store_true", help="Validate the config and exit without compiling")
  parser.add_argument("--schema", action="store_true", help="Print the embedded JSON Schema and exit")
  parser.add_argument("--json", dest="json_output", action="store_true", help="Print a machine-readable JSON result on stdout")
  parser.add_argument("-e", "--engine", choices=("auto", "pdflatex", "tectonic"), default="auto", help="TeX engine to use (default: auto)")
  parser.add_argument("--offline", action="store_true", help="Do not download attachments; use cached/local files only")
  parser.add_argument("--no-attachments", action="store_true", help="Skip all attachment rendering/downloads")
  parser.add_argument("-v", "--verbose", action="store_true", help="Print engine commands and output to stderr")
  return parser

def print_warnings(warnings):
  for warning in warnings:
    if isinstance(warning, dict):
      path = warning.get("path")
      message = warning.get("message", "")
      line = f"{path}: {message}" if path else message
    else:
      line = str(warning)
    print(f"eurogen: warning: {line}", file=sys.stderr)

def run(args):
  global ATTACHMENTS_ENABLED
  config_path = Path(args.config)
  config = load_config(config_path)
  if not isinstance(config, dict):
    raise ConfigError(
      "Configuration validation failed",
      errors=[{"path": "$", "message": "configuration root must be a JSON object"}]
    )
  profile, profile_warnings = resolve_profile(config, args.profile)
  errors, validation_warnings = validate_config_schema(config)
  warnings = profile_warnings + validation_warnings
  if errors:
    raise ConfigError("Configuration validation failed", errors=errors)

  language_override_code = None
  if args.language is not None:
    language_override_code = args.language
  elif "language" in profile:
    language_override_code = extract_language_code(profile["language"])
    if language_override_code is None:
      raise ConfigError(
        f"Unsupported language in profile: {args.profile}",
        errors=[{
          "path": f"profiles.{args.profile}.language",
          "message": "language must identify one of it, en, fr, es, de"
        }]
      )
  if language_override_code is not None:
    config = copy.deepcopy(config)
    config["language"] = {"code": language_override_code}
  config = normalize_config(config)
  language_code = config["language"]["code"]

  if args.validate:
    payload = {
      "ok": True,
      "valid": True,
      "config": str(config_path.resolve()),
      "language": language_code,
      "profile": args.profile,
      "warnings": warnings,
      "errors": []
    }
    if args.json_output:
      emit_json(payload)
    else:
      print_warnings(warnings)
      print(f"Configuration is valid: {config_path}")
    return EXIT_OK

  if args.short is True:
    short = True
  elif "short" in profile:
    short = bool(profile["short"])
  else:
    short = False

  output = Path(args.output) if args.output else Path("cv.pdf")
  if output.exists() and output.is_dir():
    raise OutputError(
      f"Output path is a directory: {output}",
      errors=[{"path": None, "message": f"Output path is a directory: {output}"}]
    )
  ensure_parent(output)
  if args.no_tex:
    tex_output = None
  elif args.tex is not None:
    tex_output = Path(args.tex)
  else:
    tex_output = output.with_suffix(".tex")
  if tex_output is not None and tex_output.exists() and tex_output.is_dir():
    raise OutputError(
      f"LaTeX output path is a directory: {tex_output}",
      errors=[{"path": None, "message": f"LaTeX output path is a directory: {tex_output}"}]
    )
  if tex_output is not None:
    ensure_parent(tex_output)

  engine, engine_path = resolve_engine(args.engine)
  workspace = BuildWorkspace(args.build_dir)
  try:
    build_dir = workspace.path
    ATTACHMENTS_ENABLED = not args.no_attachments
    Curler.build_dir = build_dir
    Curler.offline = args.offline
    Curler.downloaded = []

    cv = Curriculum(output=str(output))
    cv.addInfo(CVDocument(config, base_dir=config_path.resolve().parent))
    tex_file = build_dir / "cv.tex"
    cv.compile(short=short, tex_path=tex_file)
    if tex_output is not None:
      atomic_copy(tex_file, tex_output)
    cv.build(
      build_dir=build_dir,
      tex_name="cv.tex",
      output=output,
      engine=engine,
      engine_path=engine_path,
      verbose=args.verbose
    )
  finally:
    workspace.cleanup()

  payload = {
    "ok": True,
    "output": str(output.resolve()),
    "tex": str(tex_output.resolve()) if tex_output is not None else None,
    "language": language_code,
    "profile": args.profile,
    "warnings": warnings,
    "attachments": list(Curler.downloaded)
  }
  if args.json_output:
    emit_json(payload)
  else:
    print_warnings(warnings)
    print(f"Generated {output}")
  return EXIT_OK

def main(argv=None):
  parser = build_parser()
  args = parser.parse_args(argv)
  if args.schema:
    emit_json(build_schema())
    return EXIT_OK
  try:
    return run(args)
  except EurogenError as error:
    report_error(error, args.json_output)
    return error.exit_code
  except KeyboardInterrupt:
    return 130
  except Exception as error:
    wrapped = EurogenError(f"Unexpected error: {error}")
    report_error(wrapped, args.json_output)
    return EXIT_ERROR

if __name__ == "__main__":
  sys.exit(main())
