#!/usr/bin/env python3
import argparse
import copy
import json
import os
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

class CVBibliography:
  def __init__(self, config):
    self.title = config["title"]
    self.name = config["name"]
    self.surname = config["surname"]
    self.abbrv = config["abbrv"]
    self.address = config["address"]
    #self.mobile = config["mobile"]
    self.email = config["email"]
    self.git = config["git"]
    self.linkedin = config["linkedin"]
    self.gender = config["gender"]
    self.nationality = config["nationality"]
    #self.birthday = config["birthday"]
  
  def compile(self, short: bool):
    return "\n".join([
      "\\bibliography{europasscv_example}",
      "\\ecvbibhighlight{" + self.surname + "}{" + self.name + "}{" + self.abbrv + "}",
      "\\ecvname{" + "\\textbf{" + self.title + "} " + self.surname + " " + self.name + "}",
      "\\ecvaddress{" + self.address + "}",
      #"\\ecvmobile{" + self.mobile + "}",
      "\\ecvemail{" + self.email + "}",
      #"\\ecvgithubpage{www.github.com/" + self.git + "}",
      #"\\ecvgitlabpage{www.gitlab.com/" + self.git + "}",
      #"\\ecvlinkedinpage{www.linkedin.com/in/" + self.linkedin + "}",
      #"\\ecvgender{" + self.gender + "}",
      #"\\ecvdateofbirth{" + self.birthday + "}",
      "\\ecvnationality{" + self.nationality + "}"
    ])

class CVImport:
  def __init__(self, config):
    self.name = config["name"]
    self.codec = config["codec"]
  
  def compile(self, short: bool):
    return "\n".join([
      "% !TEX encoding = UTF-8",
      "% !TEX program = pdflatex",
      "% !TEX spellcheck = " + self.codec,
      "\\documentclass[" + self.name + ",a4paper]{europasscv}",
      "\\usepackage[" + self.name + "]{babel}",
      "\\usepackage[backend=biber,autolang=hyphen,sorting=none,style=numeric,maxbibnames=99,doi=false,isbn=false,maxcitenames=2]{biblatex}",
      "\\usepackage{csquotes}",
      "\\usepackage{europasscv-bibliography}"
    ])

class CVPersonalInfo:
  def __init__(self):
    pass
  
  def compile(self, short: bool):
    return "\\ecvpersonalinfo"

class CVPageBreak:
  def __init__(self):
    pass
  
  def compile(self, short: bool):
    return "\\pagebreak"

class CVWorkExperience:
  def __init__(self, config):
    self.start = config["start"]
    self.end = config["end"]
    self.title = config["title"]
    self.fields = config["fields"]
    self.urls = config["urls"]
    self.attachments = config["attachments"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    fields = []
    fields += [
      "\\ecvtitle{" + self.start + "--" + self.end + "}{" + self.title + "}"
    ]
    fields += [
      "\\ecvitem{}{" + field + "}" for field in self.fields
    ]
    if not short:
      fields += [
        "\\ecvitem{}{\\href{" + self.urls[url].replace("_", "\\_") + "}{Vai a " + url + ": " + self.urls[url].replace('_', '\\_') + "}}" for url in self.urls
      ]
    if ATTACHMENTS_ENABLED:
      fields += [
        "\\ecvitem{}{" + f"Allegato: {attachment}" + "}" for attachment in self.attachments
      ]
      fields += [
        "\\ecvitem{}{\\includegraphics[width=12cm]{" + Curler.curlFile(self.attachments[attachment]).replace('_', '\\_') + "}}" for attachment in self.attachments
      ]
    return "\n".join(fields)

class CVEducationExperience:
  def __init__(self, config):
    self.start = config["start"]
    self.end = config["end"]
    self.title = config["title"]
    self.fields = config["fields"]
    self.urls = config["urls"]
    self.attachments = config["attachments"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    fields = []
    fields += [
      "\\ecvtitle{" + self.start + "--" + self.end + "}{" + self.title + "}"
    ]
    fields += [
      "\\ecvitem{}{" + field + "}" for field in self.fields
    ]
    if not short:
      fields += [
        "\\ecvitem{}{\\href{" + self.urls[url].replace("_", "\\_") + "}{Vai a " + url + ": " + self.urls[url].replace('_', '\\_') + "}}" for url in self.urls
      ]
    if ATTACHMENTS_ENABLED:
      fields += [
        "\\ecvitem{}{" + f"Allegato: {attachment}" + "}" for attachment in self.attachments
      ]
      fields += [
        "\\ecvitem{}{\\includegraphics[width=12cm]{" + Curler.curlFile(self.attachments[attachment]).replace('_', '\\_') + "}}" for attachment in self.attachments
      ]
    return "\n".join(fields)

class CVPublication:
  def __init__(self, config):
    self.year = config["year"]
    self.title = config["title"]
    self.fields = config["fields"]
    self.urls = config["urls"]
    self.attachments = config["attachments"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    fields = []
    fields += [
      "\\ecvtitle{" + self.year + "}{" + self.title + "}"
    ]
    fields += [
      "\\ecvitem{}{" + field + "}" for field in self.fields
    ]
    if not short:
      fields += [
        "\\ecvitem{}{\\href{" + self.urls[url].replace("_", "\\_") + "}{Vai a " + url + ": " + self.urls[url].replace('_', '\\_') + "}}" for url in self.urls
      ]
    if ATTACHMENTS_ENABLED:
      fields += [
        "\\ecvitem{}{" + f"Allegato: {attachment}" + "}" for attachment in self.attachments
      ]
      fields += [
        "\\ecvitem{}{\\includegraphics[width=12cm]{" + Curler.curlFile(self.attachments[attachment]).replace('_', '\\_') + "}}" for attachment in self.attachments
      ]
    return "\n".join(fields)

class CVDeliverable:
  def __init__(self, config):
    self.year = config["year"]
    self.title = config["title"]
    self.fields = config["fields"]
    self.urls = config["urls"]
    self.attachments = config["attachments"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    fields = []
    fields += [
      "\\ecvtitle{" + self.year + "}{" + self.title + "}"
    ]
    fields += [
      "\\ecvitem{}{" + field + "}" for field in self.fields
    ]
    if not short:
      fields += [
        "\\ecvitem{}{\\href{" + self.urls[url].replace("_", "\\_") + "}{Vai a " + url + ": " + self.urls[url].replace('_', '\\_') + "}}" for url in self.urls
      ]
    if ATTACHMENTS_ENABLED:
      fields += [
        "\\ecvitem{}{" + f"Allegato: {attachment}" + "}" for attachment in self.attachments
      ]
      fields += [
        "\\ecvitem{}{\\includegraphics[width=12cm]{" + Curler.curlFile(self.attachments[attachment]).replace('_', '\\_') + "}}" for attachment in self.attachments
      ]
    return "\n".join(fields)

class CVLanguageSkill:
  def __init__(self, config):
    self.mothertongue = config["mothertongue"]
    self.langs = config["langs"]
  
  def compile(self, short: bool):
    text = ""
    
    text += "\n" + "\n".join([
      "\\ecvmothertongue{" + self.mothertongue + "}",
      "\\ecvlanguageheader"
    ])

    for lang in self.langs:
      text += "\n" + "\n".join([
        "\\ecvlanguage{" + lang["name"] + "}{" + "}{".join(lang["levels"]) + "}",
        "\\ecvlanguagecertificate{\\href{" + lang["certificate"]["url"] + "}{" + lang["certificate"]["issuer"] + "}}"
      ])
    
    text += "\n" + "\n".join([
      "\\ecvlanguagefooter"
    ])

    return text

class CVDigitalSkills:
  def __init__(self, config):
    self.levels = config["levels"]
  
  def compile(self, short: bool):
      return "\\ecvdigitalcompetence{" + "}{".join([ f"\\ecv{_}" for _ in self.levels]) + "}"

class CVTechSkills:
  def __init__(self, config):
    self.skills = config
  
  def compile(self, short: bool):
    text = ""

    text += "\\ecvblueitem{Competenze Tecniche}{"
    text += "\n" + "\\begin{ecvitemize}"

    for skill_name, skill_set in self.skills.items():
      text += "\n" + "\\item \\textbf{%s}: " % skill_name
      text += ", ".join(skill_set)

    text += "\n" + "\\end{ecvitemize}"
    text += "\n" + "}"

    return text

class CVPatentSkills:
  def __init__(self, config):
    self.title = config["title"]
    self.issuer = config["issuer"]
    self.start = config["start"]
    self.end = config["end"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    text = ""

    text += "\\ecvblueitem{" + self.title + "}{"
    text += "\n" + "\\begin{ecvitemize}"

    text += "\n" + "\\item Emittente: " + self.issuer
    text += "\n" + "\\item Rilasciato: " + self.start
    text += "\n" + "\\item Scadenza: " + self.end

    text += "\n" + "\\end{ecvitemize}"
    text += "\n" + "}"

    return text

class CVCertificationSkills:
  def __init__(self, config):
    self.title = config["title"]
    self.name = config["name"]
    self.number = config["number"]
    self.score = config["score"]
    self.minor = (config.get("minor") or False)
  
  def compile(self, short: bool):
    if short and self.minor:
      return ""
    text = ""

    text += "\\ecvblueitem{" + self.title + "}{"
    text += "\n" + "\\begin{ecvitemize}"

    text += "\n" + "\\item " + self.name
    text += "\n" + "\\item Numero Esame: " + self.number
    text += "\n" + "\\item Punteggio: " + self.score

    text += "\n" + "\\end{ecvitemize}"
    text += "\n" + "}"

    return text

class CVSkills:
  def __init__(self, config):
    self.skills = [
      CVLanguageSkill(config["language"]),
      CVDigitalSkills(config["digital"]),
      CVTechSkills(config["tech"])
    ] + [
      CVPatentSkills(cert) for cert in config["patents"]
    ] + [
      CVCertificationSkills(cert) for cert in config["certificates"]
    ]
  
  def compile(self, short: bool):
    text = "\\ecvsection{Competenze}"

    text += "\n" + "\n".join([_.compile(short) for _ in self.skills])
    
    return text

class CVWork:
  def __init__(self, config):
    self.experiences = [CVWorkExperience(_) for _ in config]
  
  def compile(self, short: bool):
    text = "\\ecvsection{Esperienze Lavorative}"
    text += "\n" + "\n".join([_.compile(short) for _ in self.experiences])
    return text

class CVEducation:
  def __init__(self, config):
    self.experiences = [CVEducationExperience(_) for _ in config]
  
  def compile(self, short: bool):
    text = "\\ecvsection{Istruzione e Formazione}"
    text += "\n" + "\n".join([_.compile(short) for _ in self.experiences])
    return text

class CVPublications:
  def __init__(self, config):
    self.experiences = [CVPublication(_) for _ in config]
  
  def compile(self, short: bool):
    text = "\\ecvsection{Pubblicazioni}"
    text += "\n" + "\n".join([_.compile(short) for _ in self.experiences])
    return text

class CVDeliverables:
  def __init__(self, config):
    self.experiences = [CVDeliverable(_) for _ in config]
  
  def compile(self, short: bool):
    text = "\\ecvsection{Manufatti}"
    text += "\n" + "\n".join([_.compile(short) for _ in self.experiences])
    return text

class CVPassions:
  def __init__(self, config):
    self.text = config["text"]
    self.minor = (config.get("minor") or False)

  def compile(self, short: bool):
    if short and self.minor:
      return ""
    return "\n".join([
      "\\ecvsection{Passioni}",
      "\\ecvitem{}{" + self.text + "}"
    ])

class CVDream:
  def __init__(self, config):
    self.text = config["text"]
    self.minor = (config.get("minor") or False)

  def compile(self, short: bool):
    if short and self.minor:
      return ""
    return "\n".join([
      "\\ecvsection{Aspirazioni Professionali}",
      "\\ecvitem{}{" + self.text + "}"
    ])

class CVPrivacy:
  def __init__(self):
    pass

  def compile(self, short: bool):
    return "\n".join([
      "\\ecvsection{Privacy}",
      "\\ecvitem{}{Autorizzo il trattamento dei miei dati personali presenti nel CV ai sensi dell’art. 13 d. lgs. 30 giugno 2003 n. 196 - \"Codice in materia di protezione dei dati personali\" e dell’art. 13 GDPR 679/16 - \"Regolamento europeo sulla protezione dei dati persona\"}"
    ])

class CVCopyright:
  def __init__(self):
    pass

  def compile(self, short: bool):
    return "\n".join([
      "\\ecvsection{Copyright}",
      "\\ecvitem{}{Questo documento \\`e stato generato automaticamente con il software \\textit{eurogen} sviluppato da Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), rilasciato con licenza \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3}.}"
    ])

class CVDocument:
  def __init__(self, config):
    self.preamble = [
      CVImport(config["language"]),
      CVBibliography(config["bibliography"])
    ]

    self.page = [
      CVPersonalInfo(),
      CVWork(config["work"]),
      CVPublications(config["publications"]),
      CVDeliverables(config["deliverables"]),
      CVEducation(config["education"]),
      #CVPageBreak(),
      CVSkills(config["skills"]),
      CVPassions(config["passions"]),
      CVDream(config["dream"]),
      CVPrivacy(),
      CVCopyright()
    ]
  
  def compile(self, short: bool):
    text = "\n".join([_.compile(short) for _ in self.preamble])

    text += "\n" + "\n".join([
      "\\begin{document}",
      "\\begin{europasscv}"
    ])

    text += "\n" + "\n".join([_.compile(short) for _ in self.page])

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
    "end": {"type": "string", "non_empty": True},
    "title": {"type": "string", "non_empty": True},
  }
  properties.update(_common_entry_properties())
  return {"type": "object", "required": ["start", "end", "title"], "properties": properties}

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

CONFIG_SCHEMA = {
  "type": "object",
  "required": ["language", "bibliography", "work", "publications", "deliverables", "education", "skills", "passions", "dream"],
  "properties": {
    "language": {
      "type": "language",
      "description": "Language code (it, en, fr, es, de) or object with code/name/codec."
    },
    "bibliography": {
      "type": "object",
      "required": list(BOOKKEEPING_FIELDS),
      "properties": {key: {"type": "string"} for key in BOOKKEEPING_FIELDS}
    },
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
    cv.addInfo(CVDocument(config))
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
