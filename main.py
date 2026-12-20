#!/usr/bin/env python3
import argparse
import copy
import hashlib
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
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
ATTACHMENT_TIMEOUT_SECONDS = 30
COMPILE_TIMEOUT_SECONDS = 300
ALLOWED_ATTACHMENT_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")
ATTACHMENT_SHA256_PATTERN = re.compile(r"^[0-9A-Fa-f]{64}$")

LOCALES = {
  "it": {
    "doc_option": "italian",
    "babel": "italian",
    "codec": "it_IT",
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
    "privacy_text": "Autorizzo il trattamento dei miei dati personali presenti nel CV ai sensi dell’art. 13 d. lgs. 30 giugno 2003 n. 196 - “Codice in materia di protezione dei dati personali” e dell’art. 13 GDPR 679/16 - “Regolamento europeo sulla protezione dei dati personale”",
    "copyright_text": "Questo documento \\`e stato generato automaticamente con il software \\textit{eurogen} sviluppato da Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), rilasciato con licenza \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3}.",
  },
  "en": {
    "doc_option": "english",
    "babel": "english",
    "codec": "en_GB",
    "sections": {
      "work": "Work Experience",
      "education": "Education and Training",
      "publications": "Publications",
      "deliverables": "Deliverables",
      "skills": "Skills",
      "passions": "Passions",
      "dream": "Career Aspirations",
      "privacy": "Privacy",
      "copyright": "Copyright",
    },
    "link_prefix": "Go to",
    "attachment": "Attachment",
    "present": "Present",
    "tech_skills": "Technical Skills",
    "patent_issuer": "Issuer",
    "patent_issued": "Issued",
    "patent_expiry": "Expiry",
    "certificate_exam_number": "Exam Number",
    "certificate_score": "Score",
    "privacy_text": "I authorize the processing of my personal data contained in this CV pursuant to Article 13 of Legislative Decree No. 196 of 30 June 2003 - “Personal Data Protection Code” and Article 13 of GDPR 679/16 - “European Regulation on the Protection of Personal Data”",
    "copyright_text": "This document was generated automatically with the \\textit{eurogen} software developed by Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), released under the \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3} license.",
  },
  "fr": {
    "doc_option": "french",
    "babel": "french",
    "codec": "fr_FR",
    "sections": {
      "work": "Expérience professionnelle",
      "education": "Éducation et formation",
      "publications": "Publications",
      "deliverables": "Livrables",
      "skills": "Compétences",
      "passions": "Passions",
      "dream": "Aspirations professionnelles",
      "privacy": "Confidentialité",
      "copyright": "Droits d’auteur",
    },
    "link_prefix": "Voir",
    "attachment": "Pièce jointe",
    "present": "Présent",
    "tech_skills": "Compétences techniques",
    "patent_issuer": "Émetteur",
    "patent_issued": "Délivré",
    "patent_expiry": "Expiration",
    "certificate_exam_number": "Numéro d’examen",
    "certificate_score": "Score",
    "privacy_text": "J’autorise le traitement de mes données personnelles contenues dans ce CV conformément à l’article 13 du décret législatif du 30 juin 2003 n° 196 - “Code en matière de protection des données personnelles” et à l’article 13 du RGPD 679/16 - “Règlement européen relatif à la protection des données personnelles”",
    "copyright_text": "Ce document a été généré automatiquement avec le logiciel \\textit{eurogen} développé par Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), publié sous licence \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3}.",
  },
  "es": {
    "doc_option": "spanish",
    "babel": "spanish",
    "codec": "es_ES",
    "sections": {
      "work": "Experiencia laboral",
      "education": "Educación y formación",
      "publications": "Publicaciones",
      "deliverables": "Entregables",
      "skills": "Competencias",
      "passions": "Pasiones",
      "dream": "Aspiraciones profesionales",
      "privacy": "Privacidad",
      "copyright": "Derechos de autor",
    },
    "link_prefix": "Ir a",
    "attachment": "Adjunto",
    "present": "Presente",
    "tech_skills": "Competencias técnicas",
    "patent_issuer": "Emisor",
    "patent_issued": "Expedido",
    "patent_expiry": "Vencimiento",
    "certificate_exam_number": "Número de examen",
    "certificate_score": "Puntuación",
    "privacy_text": "Autorizo el tratamiento de mis datos personales contenidos en este CV conforme al artículo 13 del Decreto Legislativo de 30 de junio de 2003 n.º 196 - “Código en materia de protección de datos personales” y al artículo 13 del RGPD 679/16 - “Reglamento europeo sobre la protección de datos personales”",
    "copyright_text": "Este documento fue generado automáticamente con el software \\textit{eurogen} desarrollado por Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}), publicado bajo la licencia \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3}.",
  },
  "de": {
    "doc_option": "german",
    "babel": "ngerman",
    "codec": "de_DE",
    "sections": {
      "work": "Berufserfahrung",
      "education": "Ausbildung und Studium",
      "publications": "Publikationen",
      "deliverables": "Ergebnisse",
      "skills": "Kompetenzen",
      "passions": "Interessen",
      "dream": "Berufliche Ziele",
      "privacy": "Datenschutz",
      "copyright": "Urheberrecht",
    },
    "link_prefix": "Link zu",
    "attachment": "Anhang",
    "present": "Heute",
    "tech_skills": "Technische Fähigkeiten",
    "patent_issuer": "Aussteller",
    "patent_issued": "Ausgestellt",
    "patent_expiry": "Ablauf",
    "certificate_exam_number": "Prüfungsnummer",
    "certificate_score": "Punktzahl",
    "privacy_text": "Ich willige in die Verarbeitung meiner in diesem Lebenslauf enthaltenen personenbezogenen Daten gemäß Art. 13 des Gesetzesdekrets vom 30. Juni 2003 Nr. 196 - „Datenschutzkodex“ und Art. 13 der DSGVO 679/16 - „Europäische Datenschutz-Grundverordnung“ ein",
    "copyright_text": "Dieses Dokument wurde automatisch mit der Software \\textit{eurogen} von Refolli Francesco (\\href{https://github.com/windflaag/eurogen}{github.com/windflaag/eurogen}) erstellt und unter der Lizenz \\href{https://www.gnu.org/licenses/gpl-3.0.html}{GNU GPL v3} veröffentlicht.",
  },
}
LANGUAGES = {
  code: {
    "name": locale["doc_option"],
    "codec": locale["codec"],
    "babel": locale["babel"],
  }
  for code, locale in LOCALES.items()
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

class ResolvedAttachment:
  def __init__(self, path, tex_path, kind, sha256):
    self.path = path
    self.tex_path = tex_path
    self.kind = kind
    self.sha256 = sha256

def ensure_attachment_directory(path, description):
  path = Path(path)
  try:
    path.mkdir(parents=True, exist_ok=True)
  except OSError as exc:
    message = f"Cannot create {description} {path}: {exc}"
    raise AttachmentError(message, errors=[{"path": None, "message": message}]) from exc
  if not path.is_dir():
    message = f"{description.capitalize()} is not a directory: {path}"
    raise AttachmentError(message, errors=[{"path": None, "message": message}])
  return path.resolve()

def default_cache_directory_candidates(build_dir):
  candidates = []
  xdg_cache = os.environ.get("XDG_CACHE_HOME")
  if xdg_cache:
    candidates.append(Path(xdg_cache).expanduser() / "eurogen")
  try:
    candidates.append(Path.home() / ".cache" / "eurogen")
  except RuntimeError:
    pass
  candidates.append(Path(build_dir) / "cache")
  unique = []
  seen = set()
  for candidate in candidates:
    key = str(candidate)
    if key not in seen:
      seen.add(key)
      unique.append(candidate)
  return unique

def resolve_cache_directory(requested, build_dir):
  if requested is not None:
    return ensure_attachment_directory(Path(requested), "attachment cache directory")
  last_error = None
  for candidate in default_cache_directory_candidates(build_dir):
    try:
      return ensure_attachment_directory(candidate, "attachment cache directory")
    except AttachmentError as error:
      last_error = error
  if last_error is not None:
    raise last_error
  return ensure_attachment_directory(Path(build_dir) / "cache", "attachment cache directory")

def _attachment_error(message, field_path=None):
  return AttachmentError(message, errors=[{"path": field_path, "message": message}])

def _sanitize_attachment_stem(name):
  stem = re.sub(r"[^A-Za-z0-9.-]+", "-", str(name))
  stem = re.sub(r"-+", "-", stem).strip("-.")
  if len(stem) > 60:
    stem = stem[:60].rstrip("-.")
  return stem or "attachment"

def _attachment_source_stem(source, remote):
  if remote:
    parsed = urllib.parse.urlparse(source)
    basename = os.path.basename(urllib.parse.unquote(parsed.path))
  else:
    basename = Path(source).name
  if not basename:
    return "attachment"
  if "." in basename and not basename.startswith("."):
    basename = basename.rsplit(".", 1)[0]
  return _sanitize_attachment_stem(basename)

def _sniff_attachment(path, label="Attachment", field_path=None):
  path = Path(path)
  try:
    with open(path, "rb") as file:
      head = file.read(8)
  except OSError as exc:
    raise _attachment_error(f"Failed to read {label.lower()} {path}: {exc}", field_path) from exc
  if head.startswith(b"%PDF-"):
    return ".pdf", "pdf"
  if head.startswith(b"\x89PNG\r\n\x1a\n"):
    return ".png", "image"
  if head.startswith(b"\xff\xd8\xff"):
    return ".jpg", "image"
  raise _attachment_error(
    f"Unsupported {label.lower()} format (expected PDF, PNG, or JPEG): {path}",
    field_path
  )

class AttachmentResolver:
  def __init__(self, build_dir, cache_dir, base_dir=None, offline=False):
    self.build_dir = Path(build_dir)
    self.cache_dir = Path(cache_dir)
    self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()
    self.offline = offline
    self.assets_dir = ensure_attachment_directory(self.build_dir / "assets", "attachment assets directory")
    self.cache_dir = ensure_attachment_directory(self.cache_dir, "attachment cache directory")
    self.recorded = []

  def _record(self, resolved):
    value = str(resolved.path)
    if value not in self.recorded:
      self.recorded.append(value)

  def _check_file_size(self, path, field_path=None, label="Attachment"):
    try:
      size = Path(path).stat().st_size
    except OSError as exc:
      raise _attachment_error(f"Failed to read {label.lower()} {path}: {exc}", field_path) from exc
    if size > MAX_ATTACHMENT_BYTES:
      limit_mib = MAX_ATTACHMENT_BYTES // (1024 * 1024)
      raise _attachment_error(
        f"{label} exceeds the {limit_mib} MiB size limit: {path}",
        field_path
      )

  def _hash_file(self, path, field_path=None, label="Attachment"):
    hasher = hashlib.sha256()
    total = 0
    try:
      with open(path, "rb") as file:
        while True:
          chunk = file.read(1024 * 1024)
          if not chunk:
            break
          total += len(chunk)
          if total > MAX_ATTACHMENT_BYTES:
            limit_mib = MAX_ATTACHMENT_BYTES // (1024 * 1024)
            raise _attachment_error(
              f"{label} exceeds the {limit_mib} MiB size limit: {path}",
              field_path
            )
          hasher.update(chunk)
    except AttachmentError:
      raise
    except OSError as exc:
      raise _attachment_error(f"Failed to read {label.lower()} {path}: {exc}", field_path) from exc
    return hasher.hexdigest()

  def _materialize(self, source_path, asset_name, kind, expected_sha256, field_path=None, label="Attachment"):
    source_path = Path(source_path)
    target = self.assets_dir / asset_name
    temp_name = None
    hasher = hashlib.sha256()
    total = 0
    try:
      temp_fd, temp_name = tempfile.mkstemp(prefix=".asset-", dir=str(self.assets_dir))
      os.close(temp_fd)
      with open(source_path, "rb") as source, open(temp_name, "wb") as destination:
        while True:
          chunk = source.read(1024 * 1024)
          if not chunk:
            break
          total += len(chunk)
          if total > MAX_ATTACHMENT_BYTES:
            limit_mib = MAX_ATTACHMENT_BYTES // (1024 * 1024)
            raise _attachment_error(
              f"{label} exceeds the {limit_mib} MiB size limit: {source_path}",
              field_path
            )
          hasher.update(chunk)
          destination.write(chunk)
      digest = hasher.hexdigest()
      if expected_sha256 is not None and digest != expected_sha256.lower():
        raise _attachment_error(
          f"SHA-256 checksum mismatch for {label.lower()} {source_path}: expected {expected_sha256.lower()}, got {digest}",
          field_path
        )
      os.replace(temp_name, target)
      temp_name = None
    except AttachmentError:
      raise
    except OSError as exc:
      raise _attachment_error(f"Failed to copy {label.lower()} {source_path}: {exc}", field_path) from exc
    finally:
      if temp_name is not None:
        try:
          os.unlink(temp_name)
        except OSError:
          pass
    return ResolvedAttachment(target, "assets/" + asset_name, kind, digest)

  def _parse_spec(self, spec, field_path=None):
    if isinstance(spec, str):
      return spec.strip(), None, None
    if isinstance(spec, dict):
      sha256 = spec.get("sha256")
      if sha256 is not None:
        sha256 = str(sha256).strip().lower()
        if not ATTACHMENT_SHA256_PATTERN.match(sha256):
          raise _attachment_error("Invalid SHA-256 checksum format", field_path)
      if "url" in spec:
        return str(spec["url"]).strip(), sha256, "url"
      if "path" in spec:
        return str(spec["path"]).strip(), sha256, "path"
    raise _attachment_error("Invalid attachment specification", field_path)

  def _resolve_local(self, source, expected_sha256, field_path, label):
    source_path = Path(source).expanduser()
    if not source_path.is_absolute():
      source_path = self.base_dir / source_path
    try:
      source_path = source_path.resolve()
    except OSError:
      source_path = source_path.absolute()
    if not source_path.is_file():
      raise _attachment_error(f"{label} not found: {source_path}", field_path)
    self._check_file_size(source_path, field_path, label)
    ext, kind = _sniff_attachment(source_path, label, field_path)
    stem = _attachment_source_stem(source_path.name, remote=False)
    source_hash = hashlib.sha256(str(source_path).encode("utf-8")).hexdigest()[:16]
    asset_name = f"{source_hash}-{stem}{ext}"
    return self._materialize(source_path, asset_name, kind, expected_sha256, field_path, label)

  def _cache_candidates(self, url_hash):
    if not self.cache_dir.is_dir():
      return []
    prefix = url_hash[:16] + "-"
    try:
      candidates = [
        entry for entry in self.cache_dir.iterdir()
        if entry.is_file() and entry.name.startswith(prefix) and entry.suffix.lower() in ALLOWED_ATTACHMENT_EXTENSIONS
      ]
    except OSError:
      return []
    return sorted(candidates)

  def _validate_cached_file(self, path, expected_sha256, field_path, label):
    self._check_file_size(path, field_path, label)
    ext, kind = _sniff_attachment(path, label, field_path)
    if expected_sha256 is not None:
      digest = self._hash_file(path, field_path, label)
      if digest != expected_sha256.lower():
        raise _attachment_error(
          f"SHA-256 checksum mismatch for cached {label.lower()} {path}: expected {expected_sha256.lower()}, got {digest}",
          field_path
        )
    return ext, kind

  def _download_to_cache(self, url, url_hash, stem, expected_sha256, field_path, label):
    temp_name = None
    hasher = hashlib.sha256()
    total = 0
    try:
      temp_fd, temp_name = tempfile.mkstemp(prefix=".download-", dir=str(self.cache_dir))
      os.close(temp_fd)
      request = urllib.request.Request(url, headers={"User-Agent": f"eurogen/{__version__}"})
      try:
        with urllib.request.urlopen(request, timeout=ATTACHMENT_TIMEOUT_SECONDS) as response:
          status = getattr(response, "status", None)
          if status is None:
            status = response.getcode()
          if status != 200:
            raise _attachment_error(
              f"Failed to download {label.lower()} {url}: HTTP status {status}",
              field_path
            )
          content_length = response.headers.get("Content-Length") if response.headers else None
          if content_length is not None:
            try:
              declared_size = int(content_length)
            except ValueError:
              declared_size = None
            if declared_size is not None and declared_size > MAX_ATTACHMENT_BYTES:
              limit_mib = MAX_ATTACHMENT_BYTES // (1024 * 1024)
              raise _attachment_error(
                f"{label} exceeds the {limit_mib} MiB size limit: {url}",
                field_path
              )
          with open(temp_name, "wb") as destination:
            while True:
              chunk = response.read(1024 * 1024)
              if not chunk:
                break
              total += len(chunk)
              if total > MAX_ATTACHMENT_BYTES:
                limit_mib = MAX_ATTACHMENT_BYTES // (1024 * 1024)
                raise _attachment_error(
                  f"{label} exceeds the {limit_mib} MiB size limit: {url}",
                  field_path
                )
              hasher.update(chunk)
              destination.write(chunk)
      except AttachmentError:
        raise
      except urllib.error.HTTPError as exc:
        raise _attachment_error(
          f"Failed to download {label.lower()} {url}: HTTP {exc.code} {exc.reason}",
          field_path
        ) from exc
      except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise _attachment_error(
          f"Failed to download {label.lower()} {url}: {exc}",
          field_path
        ) from exc
      ext, kind = _sniff_attachment(temp_name, label, field_path)
      digest = hasher.hexdigest()
      if expected_sha256 is not None and digest != expected_sha256.lower():
        raise _attachment_error(
          f"SHA-256 checksum mismatch for {label.lower()} {url}: expected {expected_sha256.lower()}, got {digest}",
          field_path
        )
      final_name = f"{url_hash[:16]}-{stem}{ext}"
      final_path = self.cache_dir / final_name
      os.replace(temp_name, final_path)
      temp_name = None
      for candidate in self._cache_candidates(url_hash):
        if candidate.name != final_name:
          try:
            candidate.unlink()
          except OSError:
            pass
      return final_path, ext, kind
    except OSError as exc:
      raise _attachment_error(
        f"Failed to cache {label.lower()} {url}: {exc}",
        field_path
      ) from exc
    finally:
      if temp_name is not None:
        try:
          os.unlink(temp_name)
        except OSError:
          pass

  def _resolve_url(self, url, expected_sha256, field_path, label):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
      raise _attachment_error(f"Unsupported attachment URL scheme: {url}", field_path)
    url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
    stem = _attachment_source_stem(url, remote=True)
    cached = self._cache_candidates(url_hash)
    cached_error = None
    for candidate in cached:
      try:
        ext, kind = self._validate_cached_file(candidate, expected_sha256, field_path, label)
        asset_name = f"{url_hash[:16]}-{stem}{ext}"
        return self._materialize(candidate, asset_name, kind, expected_sha256, field_path, label)
      except AttachmentError as error:
        cached_error = error
    if self.offline:
      if cached_error is not None:
        raise cached_error
      raise _attachment_error(f"Offline mode: {label.lower()} is not cached: {url}", field_path)
    for candidate in cached:
      try:
        candidate.unlink()
      except OSError:
        pass
    cache_path, ext, kind = self._download_to_cache(
      url, url_hash, stem, expected_sha256, field_path, label
    )
    asset_name = f"{url_hash[:16]}-{stem}{ext}"
    return self._materialize(cache_path, asset_name, kind, expected_sha256, field_path, label)

  def resolve(self, spec, field_path=None, record=True, require_kind=None, label="Attachment"):
    source, expected_sha256, hint = self._parse_spec(spec, field_path)
    if not source:
      raise _attachment_error(f"{label} source is empty", field_path)
    parsed = urllib.parse.urlparse(source)
    is_remote = hint == "url" or (
      hint is None and parsed.scheme.lower() in ("http", "https")
    )
    if hint is None and not is_remote and "://" in source:
      raise _attachment_error(f"Unsupported attachment URL scheme: {source}", field_path)
    if is_remote:
      resolved = self._resolve_url(source, expected_sha256, field_path, label)
    else:
      resolved = self._resolve_local(source, expected_sha256, field_path, label)
    if require_kind is not None and resolved.kind != require_kind:
      expected_text = "an image (PNG or JPEG)" if require_kind == "image" else require_kind
      raise _attachment_error(
        f"{label} must be {expected_text}: {source}",
        field_path
      )
    if record:
      self._record(resolved)
    return resolved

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
  return LOCALES.get(code, LOCALES["it"])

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
  def __init__(self, config, document_config, base_dir=None, resolver=None):
    self.config = config
    self.raw_latex = document_raw_latex(document_config)
    self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()
    self.resolver = resolver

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
      if self.resolver is None:
        self.resolver = AttachmentResolver(
          build_dir=Path.cwd() / "build",
          cache_dir=Path.cwd() / "build" / "cache",
          base_dir=self.base_dir
        )
      resolved_photo = self.resolver.resolve(
        config["photo"],
        field_path="bibliography.photo",
        record=False,
        require_kind="image",
        label="Profile photo"
      )
      lines.append("\\ecvpicture[width=3.8cm]{" + resolved_photo.tex_path + "}")
    return "\n".join(lines)

class CVImport:
  def __init__(self, config):
    self.name = config["name"]
    self.babel = config.get("babel", self.name)
    self.codec = config["codec"]

  def compile(self, short: bool):
    return "\n".join([
      "% !TEX encoding = UTF-8",
      "% !TEX program = pdflatex",
      "% !TEX spellcheck = " + str(self.codec).replace("\n", " "),
      "\\documentclass[" + self.name + ",a4paper]{europasscv}",
      "\\usepackage[" + self.babel + "]{babel}"
    ])

class CVPersonalInfo:
  def __init__(self):
    pass

  def compile(self, short: bool):
    return "\\ecvpersonalinfo"

class CVEntry:
  def __init__(self, document_config, kind, config, labels, resolver):
    self.document = document_config
    self.kind = kind
    self.config = config
    self.labels = labels
    self.resolver = resolver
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
        resolved = self.resolver.resolve(target)
        filename = resolved.tex_path
        if resolved.kind == "pdf":
          lines.append(
            "\\ecvitem{}{\\includegraphics[page=1,width=12cm]{" + filename + "}}"
          )
        else:
          lines.append(
            "\\ecvitem{}{\\includegraphics[width=12cm]{" + filename + "}}"
          )
    return "\n".join(lines)

class CVEntryList:
  def __init__(self, document_config, kind, entries, labels, resolver):
    self.document = document_config
    self.kind = kind
    self.labels = labels
    self.resolver = resolver
    date_field = "start" if kind in ("work", "education") else "year"
    self.entries = sort_entries(entries, date_field, document_config.get("sort", "none"))

  def compile(self, short: bool):
    parts = [
      CVEntry(self.document, self.kind, entry, self.labels, self.resolver).compile(short)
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
  def __init__(self, config, base_dir=None, resolver=None):
    self.config = config
    self.labels = get_locale(config)
    self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()
    if resolver is None:
      resolver = AttachmentResolver(
        build_dir=Path.cwd() / "build",
        cache_dir=Path.cwd() / "build" / "cache",
        base_dir=self.base_dir
      )
    self.resolver = resolver
    self.preamble = [
      CVImport(config["language"]),
      CVBibliography(
        config["bibliography"], config, base_dir=self.base_dir, resolver=self.resolver
      )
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
          CVEntryList(config, kind, config.get(key, []), labels, self.resolver)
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

def tail_text(value, limit=4000):
  if value is None:
    return ""
  if isinstance(value, bytes):
    value = value.decode("utf-8", errors="replace")
  text = str(value).strip()
  if len(text) <= limit:
    return text
  return "..." + text[-limit:]

def read_tail(path, limit=4000):
  try:
    if Path(path).is_file():
      return tail_text(Path(path).read_text(encoding="utf-8", errors="replace"), limit)
  except OSError:
    pass
  return ""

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

  def _unlink_quietly(self, path):
    try:
      if path.exists() and not path.is_dir():
        path.unlink()
    except OSError:
      pass

  def _remove_stale_artifact(self, path):
    if not path.exists() and not path.is_symlink():
      return
    if path.is_dir() and not path.is_symlink():
      message = f"Cannot replace build artifact directory: {path}"
      raise OutputError(message, errors=[{"path": None, "message": message}])
    try:
      path.unlink()
    except OSError as exc:
      message = f"Cannot remove stale build artifact {path}: {exc}"
      raise OutputError(message, errors=[{"path": None, "message": message}]) from exc
  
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
    produced = build_dir / (Path(tex_name).stem + ".pdf")
    log_path = build_dir / (Path(tex_name).stem + ".log")
    self._remove_stale_artifact(produced)
    self._remove_stale_artifact(log_path)

    def failure_detail(summary, stdout="", stderr=""):
      parts = [summary]
      seen = {summary}
      for label, value in (("stderr", stderr), ("stdout", stdout)):
        tail = tail_text(value, 2000)
        if tail and tail not in seen:
          parts.append(f"{label}:\n{tail}")
          seen.add(tail)
      log_tail = read_tail(log_path, 4000)
      if log_tail and log_tail not in seen:
        parts.append(f"log:\n{log_tail}")
      return "\n".join(parts)

    if verbose:
      print(f"[eurogen] running: {' '.join(command)} (cwd={build_dir})", file=sys.stderr)
    try:
      completed = subprocess.run(
        command,
        cwd=str(build_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=COMPILE_TIMEOUT_SECONDS
      )
    except subprocess.TimeoutExpired as exc:
      summary = f"TeX engine timed out after {COMPILE_TIMEOUT_SECONDS} seconds"
      detail = failure_detail(summary, exc.stdout, exc.stderr)
      self._unlink_quietly(produced)
      raise CompileError(summary, errors=[{"path": None, "message": detail}]) from exc
    except OSError as exc:
      message = f"Failed to start {engine}: {exc}"
      raise DependencyError(message, errors=[{"path": None, "message": message}]) from exc
    if verbose:
      if completed.stdout:
        print(completed.stdout, file=sys.stderr, end="" if completed.stdout.endswith("\n") else "\n")
      if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="" if completed.stderr.endswith("\n") else "\n")
    if completed.returncode != 0:
      detail = failure_detail(
        f"{engine} exited with code {completed.returncode}",
        completed.stdout,
        completed.stderr
      )
      self._unlink_quietly(produced)
      raise CompileError(
        "LaTeX compilation failed",
        errors=[{"path": None, "message": detail}]
      )
    if not produced.is_file():
      detail = failure_detail(
        f"Expected output not found: {produced}",
        completed.stdout,
        completed.stderr
      )
      raise CompileError(
        "LaTeX compilation did not produce a PDF",
        errors=[{"path": None, "message": detail}]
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
  tmp_name = None
  try:
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destination.name}.", dir=str(destination.parent))
    os.close(fd)
    shutil.copyfile(source, tmp_name)
    current_umask = os.umask(0)
    os.umask(current_umask)
    os.chmod(tmp_name, 0o666 & ~current_umask)
    os.replace(tmp_name, destination)
    tmp_name = None
  except OSError as exc:
    if tmp_name is not None:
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
      try:
        self._temp.cleanup()
      except OSError:
        pass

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
    message = f"TeX engine not found on PATH: {requested}; install it or choose another --engine"
    raise DependencyError(message, errors=[{"path": None, "message": message}])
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
  return profile, []

def entry_matches_profile_filters(entry, include_tags, exclude_tags):
  if not isinstance(entry, dict):
    return True
  tags = entry.get("tags", [])
  tag_set = {tag for tag in tags if isinstance(tag, str)} if isinstance(tags, list) else set()
  if include_tags and not (tag_set & include_tags):
    return False
  if exclude_tags and (tag_set & exclude_tags):
    return False
  return True

def apply_profile_settings(config, profile):
  if not profile:
    return config
  if "hidden_sections" in profile:
    hidden = config.get("hidden_sections")
    hidden = list(hidden) if isinstance(hidden, list) else []
    for section in profile["hidden_sections"]:
      if section not in hidden:
        hidden.append(section)
    config["hidden_sections"] = hidden
  if "section_order" in profile:
    config["section_order"] = list(profile["section_order"])
  include_tags = set(profile.get("include_tags") or [])
  exclude_tags = set(profile.get("exclude_tags") or [])
  if include_tags or exclude_tags:
    for section in ("work", "education", "publications", "deliverables"):
      entries = config.get(section)
      if isinstance(entries, list):
        config[section] = [
          entry for entry in entries
          if entry_matches_profile_filters(entry, include_tags, exclude_tags)
        ]
    skills = config.get("skills")
    if isinstance(skills, dict):
      for key in ("patents", "certificates"):
        entries = skills.get(key)
        if isinstance(entries, list):
          skills[key] = [
            entry for entry in entries
            if entry_matches_profile_filters(entry, include_tags, exclude_tags)
          ]
    for key in ("passions", "dream"):
      block = config.get(key)
      if isinstance(block, dict) and not entry_matches_profile_filters(block, include_tags, exclude_tags):
        config.pop(key, None)
  return config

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
      "description": "Map of display label to attachment string or object with url/path and optional sha256."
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
      "include_tags": _string_list_schema(
        non_empty=True,
        description="Keep only entries tagged with at least one of these tags."
      ),
      "exclude_tags": _string_list_schema(
        non_empty=True,
        description="Hide entries tagged with any of these tags."
      ),
      "hidden_sections": _string_list_schema(
        enum=SECTION_KEYS,
        unique=True,
        description="Sections to omit in this profile, merged with document hidden_sections."
      ),
      "section_order": _string_list_schema(
        enum=SECTION_KEYS,
        unique=True,
        description="Preferred section order in this profile."
      ),
      "attachments": {
        "type": "boolean",
        "description": "Enable or disable entry attachments; in short mode attachments are skipped unless this is true."
      }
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

def validate_attachment_url(value, path, errors):
  validate_url_value(value, path, errors)
  if not isinstance(value, str) or not value.strip():
    return
  normalized = normalize_url(value)
  scheme = urllib.parse.urlparse(normalized).scheme.lower()
  if scheme not in ("http", "https"):
    errors.append({"path": path, "message": "attachment URL must use http or https"})

def validate_attachment_value(value, path, errors, warnings):
  target = path or "$"
  if isinstance(value, str):
    if not value.strip():
      errors.append({"path": target, "message": "expected a non-empty attachment URL or path"})
      return
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme.lower() in ("http", "https"):
      validate_url_value(value, target, errors)
    elif "://" in value:
      errors.append({"path": target, "message": "unsupported attachment URL scheme; expected http or https"})
    return
  if isinstance(value, dict):
    allowed = {"url", "path", "sha256"}
    for key in value:
      if key not in allowed:
        warnings.append({"path": _child_path(target, key), "message": "unknown field"})
    has_url = "url" in value
    has_path = "path" in value
    if has_url and has_path:
      errors.append({"path": target, "message": "specify exactly one of url or path"})
    elif not has_url and not has_path:
      errors.append({"path": target, "message": "object must include url or path"})
    if has_url:
      item = value.get("url")
      url_path = _child_path(target, "url")
      if not isinstance(item, str) or not item.strip():
        errors.append({"path": url_path, "message": "expected a non-empty URL string"})
      else:
        validate_attachment_url(item, url_path, errors)
    if has_path:
      item = value.get("path")
      path_field = _child_path(target, "path")
      if not isinstance(item, str) or not item.strip():
        errors.append({"path": path_field, "message": "expected a non-empty path string"})
    if "sha256" in value:
      digest = value.get("sha256")
      sha_path = _child_path(target, "sha256")
      if not isinstance(digest, str):
        errors.append({"path": sha_path, "message": "expected a SHA-256 hex string"})
      elif not ATTACHMENT_SHA256_PATTERN.match(digest.strip()):
        errors.append({"path": sha_path, "message": "expected 64 hexadecimal characters"})
    return
  errors.append({"path": target, "message": "expected attachment string or object with url/path"})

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
      errors.append({"path": path or "$", "message": "expected object of label -> attachment"})
      return
    for label, item in value.items():
      child = _child_path(path, label)
      if not isinstance(label, str) or not label.strip():
        errors.append({"path": child, "message": "label must be a non-empty string"})
      validate_attachment_value(item, child, errors, warnings)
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
      attachments = entry.get("attachments", {})
      if isinstance(attachments, dict):
        for spec in attachments.values():
          if isinstance(spec, dict):
            if isinstance(spec.get("url"), str):
              spec["url"] = normalize_url(spec["url"])
            if isinstance(spec.get("sha256"), str):
              spec["sha256"] = spec["sha256"].strip().lower()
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
    output = {
      "type": "object",
      "additionalProperties": {
        "oneOf": [
          {"type": "string", "minLength": 1},
          {
            "type": "object",
            "properties": {
              "url": {"type": "string", "minLength": 1},
              "path": {"type": "string", "minLength": 1},
              "sha256": {"type": "string", "pattern": "^[0-9A-Fa-f]{64}$"}
            },
            "oneOf": [
              {"required": ["url"]},
              {"required": ["path"]}
            ]
          }
        ]
      }
    }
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
  parser.add_argument("--no-attachments", action="store_true", help="Skip entry attachment download/rendering")
  parser.add_argument("--cache-dir", default=None, metavar="PATH", help="Attachment download cache directory (default: $XDG_CACHE_HOME/eurogen or ~/.cache/eurogen)")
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
  if profile:
    config = apply_profile_settings(config, profile)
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

  engine, engine_path = resolve_engine(args.engine)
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

  workspace = BuildWorkspace(args.build_dir)
  try:
    build_dir = workspace.path
    if args.no_attachments:
      attachments_enabled = False
    elif "attachments" in profile:
      attachments_enabled = bool(profile["attachments"])
    else:
      attachments_enabled = not short
    ATTACHMENTS_ENABLED = attachments_enabled
    cache_dir = resolve_cache_directory(args.cache_dir, build_dir)
    base_dir = config_path.resolve().parent
    resolver = AttachmentResolver(
      build_dir=build_dir,
      cache_dir=cache_dir,
      base_dir=base_dir,
      offline=args.offline
    )

    cv = Curriculum(output=str(output))
    cv.addInfo(CVDocument(config, base_dir=base_dir, resolver=resolver))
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
    attachments_used = list(resolver.recorded)
  finally:
    workspace.cleanup()

  payload = {
    "ok": True,
    "output": str(output.resolve()),
    "tex": str(tex_output.resolve()) if tex_output is not None else None,
    "language": language_code,
    "profile": args.profile,
    "warnings": warnings,
    "attachments": attachments_used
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
