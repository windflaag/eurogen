#!/usr/bin/env python3
import argparse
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

def normalize_language(raw_language, override=None, override_path="language"):
  if override is not None:
    code = resolve_language_code(override)
    if code is None:
      raise ConfigError(
        f"Unsupported language: {override}",
        errors=[{"path": override_path, "message": f"Unsupported language {override!r}; expected one of it, en, fr, es, de"}]
      )
    return code, dict(LANGUAGES[code])
  if isinstance(raw_language, str):
    code = resolve_language_code(raw_language)
    if code is None:
      raise ConfigError(
        "Unsupported language configuration",
        errors=[{"path": "language", "message": f"Unsupported language {raw_language!r}; expected one of it, en, fr, es, de"}]
      )
    return code, dict(LANGUAGES[code])
  if isinstance(raw_language, dict):
    code = resolve_language_code(raw_language.get("code")) or resolve_language_code(raw_language.get("name"))
    if code is None:
      raise ConfigError(
        "Unsupported language configuration",
        errors=[{"path": "language", "message": "language must identify one of it, en, fr, es, de"}]
      )
    normalized = dict(LANGUAGES[code])
    if isinstance(raw_language.get("name"), str) and raw_language["name"] in LANGUAGE_NAMES:
      normalized["name"] = raw_language["name"]
    if isinstance(raw_language.get("codec"), str) and raw_language["codec"]:
      normalized["codec"] = raw_language["codec"]
    return code, normalized
  raise ConfigError(
    "Missing or invalid language configuration",
    errors=[{"path": "language", "message": "expected a language code string or an object with name/codec"}]
  )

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
  if "short" in profile and not isinstance(profile["short"], bool):
    raise ConfigError(
      f"Invalid profile: {profile_name}",
      errors=[{"path": f"profiles.{profile_name}.short", "message": "expected a boolean"}]
    )
  supported_now = {"language", "short"}
  warnings = [
    f"Profile '{profile_name}' key '{key}' is not applied yet"
    for key in profile if key not in supported_now
  ]
  return profile, warnings

def validate_config(config):
  errors = []
  def add(path, message):
    errors.append({"path": path, "message": message})
  if not isinstance(config, dict):
    add("$", "configuration root must be a JSON object")
    return errors

  expected_types = [
    ("language", dict),
    ("bibliography", dict),
    ("work", list),
    ("publications", list),
    ("deliverables", list),
    ("education", list),
    ("skills", dict),
    ("passions", dict),
    ("dream", dict),
  ]
  for key, expected in expected_types:
    if key not in config:
      add(key, "missing required field")
    elif not isinstance(config[key], expected):
      add(key, f"expected {expected.__name__}")

  language = config.get("language")
  if isinstance(language, dict):
    for key in ("name", "codec"):
      value = language.get(key)
      if not isinstance(value, str) or not value:
        add(f"language.{key}", "expected a non-empty string")

  bibliography = config.get("bibliography")
  if isinstance(bibliography, dict):
    for key in ("title", "name", "surname", "abbrv", "address", "email", "git", "linkedin", "gender", "nationality"):
      if key not in bibliography:
        add(f"bibliography.{key}", "missing required field")
      elif not isinstance(bibliography[key], str):
        add(f"bibliography.{key}", "expected string")

  def check_string_list(value, path):
    if not isinstance(value, list):
      add(path, "expected array")
      return
    for index, item in enumerate(value):
      if not isinstance(item, str):
        add(f"{path}[{index}]", "expected string")

  def check_string_map(value, path):
    if not isinstance(value, dict):
      add(path, "expected object")
      return
    for key, item in value.items():
      if not isinstance(key, str) or not isinstance(item, str):
        add(path, "expected string-to-string map")
        return

  def check_optional_minor(entry, path):
    if "minor" in entry and not isinstance(entry["minor"], bool):
      add(f"{path}.minor", "expected boolean")

  for section in ("work", "education"):
    entries = config.get(section)
    if not isinstance(entries, list):
      continue
    for index, entry in enumerate(entries):
      path = f"{section}[{index}]"
      if not isinstance(entry, dict):
        add(path, "expected object")
        continue
      for key in ("start", "end", "title"):
        if key not in entry:
          add(f"{path}.{key}", "missing required field")
        elif not isinstance(entry[key], str):
          add(f"{path}.{key}", "expected string")
      for key in ("fields", "urls", "attachments"):
        if key not in entry:
          add(f"{path}.{key}", "missing required field")
      if "fields" in entry:
        check_string_list(entry["fields"], f"{path}.fields")
      if "urls" in entry:
        check_string_map(entry["urls"], f"{path}.urls")
      if "attachments" in entry:
        check_string_map(entry["attachments"], f"{path}.attachments")
      check_optional_minor(entry, path)

  for section in ("publications", "deliverables"):
    entries = config.get(section)
    if not isinstance(entries, list):
      continue
    for index, entry in enumerate(entries):
      path = f"{section}[{index}]"
      if not isinstance(entry, dict):
        add(path, "expected object")
        continue
      for key in ("year", "title"):
        if key not in entry:
          add(f"{path}.{key}", "missing required field")
        elif not isinstance(entry[key], str):
          add(f"{path}.{key}", "expected string")
      for key in ("fields", "urls", "attachments"):
        if key not in entry:
          add(f"{path}.{key}", "missing required field")
      if "fields" in entry:
        check_string_list(entry["fields"], f"{path}.fields")
      if "urls" in entry:
        check_string_map(entry["urls"], f"{path}.urls")
      if "attachments" in entry:
        check_string_map(entry["attachments"], f"{path}.attachments")
      check_optional_minor(entry, path)

  skills = config.get("skills")
  if isinstance(skills, dict):
    for key in ("language", "digital", "tech", "patents", "certificates"):
      if key not in skills:
        add(f"skills.{key}", "missing required field")
    language_skills = skills.get("language")
    if isinstance(language_skills, dict):
      if not isinstance(language_skills.get("mothertongue"), str):
        add("skills.language.mothertongue", "expected string")
      langs = language_skills.get("langs")
      if not isinstance(langs, list):
        add("skills.language.langs", "expected array")
      else:
        for index, lang in enumerate(langs):
          path = f"skills.language.langs[{index}]"
          if not isinstance(lang, dict):
            add(path, "expected object")
            continue
          if not isinstance(lang.get("name"), str):
            add(f"{path}.name", "expected string")
          levels = lang.get("levels")
          if not isinstance(levels, list) or len(levels) != 5 or not all(isinstance(level, str) for level in levels):
            add(f"{path}.levels", "expected array of exactly 5 strings")
          certificate = lang.get("certificate")
          if not isinstance(certificate, dict):
            add(f"{path}.certificate", "expected object")
          else:
            for key in ("issuer", "url"):
              if not isinstance(certificate.get(key), str):
                add(f"{path}.certificate.{key}", "expected string")
    digital = skills.get("digital")
    if isinstance(digital, dict):
      levels = digital.get("levels")
      if not isinstance(levels, list) or len(levels) != 5 or not all(isinstance(level, str) for level in levels):
        add("skills.digital.levels", "expected array of exactly 5 strings")
      else:
        for index, level in enumerate(levels):
          if level not in {"Basic", "Independent", "Proficient"}:
            add(f"skills.digital.levels[{index}]", "expected one of Basic, Independent, Proficient")
    tech = skills.get("tech")
    if isinstance(tech, dict):
      for key, values in tech.items():
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
          add(f"skills.tech.{key}", "expected array of strings")
    def check_skill_entries(key, fields):
      entries = skills.get(key)
      if not isinstance(entries, list):
        add(f"skills.{key}", "expected array")
        return
      for index, entry in enumerate(entries):
        path = f"skills.{key}[{index}]"
        if not isinstance(entry, dict):
          add(path, "expected object")
          continue
        for field in fields:
          if not isinstance(entry.get(field), str):
            add(f"{path}.{field}", "expected string")
        check_optional_minor(entry, path)
    check_skill_entries("patents", ("title", "issuer", "start", "end"))
    check_skill_entries("certificates", ("title", "name", "number", "score"))

  passions = config.get("passions")
  if isinstance(passions, dict) and not isinstance(passions.get("text"), str):
    add("passions.text", "expected string")
  dream = config.get("dream")
  if isinstance(dream, dict):
    if not isinstance(dream.get("text"), str):
      add("dream.text", "expected string")
    check_optional_minor(dream, "dream")

  if "profiles" in config:
    profiles = config["profiles"]
    if not isinstance(profiles, dict):
      add("profiles", "expected object")
    else:
      for name, profile in profiles.items():
        if not isinstance(profile, dict):
          add(f"profiles.{name}", "expected object")
  return errors

def build_schema():
  string_list = {"type": "array", "items": {"type": "string"}}
  string_map = {"type": "object", "additionalProperties": {"type": "string"}}
  work_entry = {
    "type": "object",
    "required": ["start", "end", "title", "fields", "urls", "attachments"],
    "properties": {
      "start": {"type": "string"},
      "end": {"type": "string"},
      "title": {"type": "string"},
      "fields": string_list,
      "urls": string_map,
      "attachments": string_map,
      "minor": {"type": "boolean"}
    }
  }
  year_entry = {
    "type": "object",
    "required": ["year", "title", "fields", "urls", "attachments"],
    "properties": {
      "year": {"type": "string"},
      "title": {"type": "string"},
      "fields": string_list,
      "urls": string_map,
      "attachments": string_map,
      "minor": {"type": "boolean"}
    }
  }
  return {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Eurogen CV configuration",
    "description": "Current Eurogen input configuration schema.",
    "type": "object",
    "required": ["language", "bibliography", "work", "publications", "deliverables", "education", "skills", "passions", "dream"],
    "properties": {
      "language": {
        "oneOf": [
          {"type": "string", "enum": list(LANGUAGES.keys())},
          {
            "type": "object",
            "required": ["name", "codec"],
            "properties": {
              "name": {"type": "string"},
              "codec": {"type": "string"}
            }
          }
        ]
      },
      "bibliography": {
        "type": "object",
        "required": ["title", "name", "surname", "abbrv", "address", "email", "git", "linkedin", "gender", "nationality"],
        "properties": {
          key: {"type": "string"}
          for key in ("title", "name", "surname", "abbrv", "address", "email", "git", "linkedin", "gender", "nationality")
        }
      },
      "work": {"type": "array", "items": work_entry},
      "education": {"type": "array", "items": work_entry},
      "publications": {"type": "array", "items": year_entry},
      "deliverables": {"type": "array", "items": year_entry},
      "skills": {
        "type": "object",
        "required": ["language", "digital", "tech", "patents", "certificates"],
        "properties": {
          "language": {
            "type": "object",
            "required": ["mothertongue", "langs"],
            "properties": {
              "mothertongue": {"type": "string"},
              "langs": {
                "type": "array",
                "items": {
                  "type": "object",
                  "required": ["name", "levels", "certificate"],
                  "properties": {
                    "name": {"type": "string"},
                    "levels": {"type": "array", "items": {"type": "string"}, "minItems": 5, "maxItems": 5},
                    "certificate": {
                      "type": "object",
                      "required": ["issuer", "url"],
                      "properties": {"issuer": {"type": "string"}, "url": {"type": "string"}}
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
              "levels": {
                "type": "array",
                "items": {"type": "string", "enum": ["Basic", "Independent", "Proficient"]},
                "minItems": 5,
                "maxItems": 5
              }
            }
          },
          "tech": {"type": "object", "additionalProperties": string_list},
          "patents": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["title", "issuer", "start", "end"],
              "properties": {
                "title": {"type": "string"},
                "issuer": {"type": "string"},
                "start": {"type": "string"},
                "end": {"type": "string"},
                "minor": {"type": "boolean"}
              }
            }
          },
          "certificates": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["title", "name", "number", "score"],
              "properties": {
                "title": {"type": "string"},
                "name": {"type": "string"},
                "number": {"type": "string"},
                "score": {"type": "string"},
                "minor": {"type": "boolean"}
              }
            }
          }
        }
      },
      "passions": {
        "type": "object",
        "required": ["text"],
        "properties": {"text": {"type": "string"}}
      },
      "dream": {
        "type": "object",
        "required": ["text"],
        "properties": {"text": {"type": "string"}, "minor": {"type": "boolean"}}
      },
      "profiles": {"type": "object", "additionalProperties": {"type": "object"}}
    }
  }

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

def run(args):
  global ATTACHMENTS_ENABLED
  config_path = Path(args.config)
  config = load_config(config_path)
  if not isinstance(config, dict):
    raise ConfigError(
      "Configuration validation failed",
      errors=[{"path": "$", "message": "configuration root must be a JSON object"}]
    )
  profile, warnings = resolve_profile(config, args.profile)
  language_override = args.language
  override_path = "language"
  if language_override is None and "language" in profile:
    language_override = profile["language"]
    override_path = f"profiles.{args.profile}.language"
  language_code, language_config = normalize_language(
    config.get("language"),
    override=language_override,
    override_path=override_path
  )
  config["language"] = language_config

  errors = validate_config(config)
  if errors:
    raise ConfigError("Configuration validation failed", errors=errors)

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
      for warning in warnings:
        print(f"eurogen: warning: {warning}", file=sys.stderr)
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
    for warning in warnings:
      print(f"eurogen: warning: {warning}", file=sys.stderr)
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
