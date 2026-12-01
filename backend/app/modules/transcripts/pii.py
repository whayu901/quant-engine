"""PII detection + masking for transcripts (UU PDP) — pure Python, deterministic, no LLM, no DB.

    ctx = PiiContext.from_transcript(transcript, project_terms)
    mask_text("Hubungi Bu Sari di 0812-3456-7890", ctx)
        -> MaskResult(text="Hubungi Bu [NAMA_1] di [TELEPON]", findings=[...])
    mask_turns(turns, ctx)           # same type back, `.text` masked, everything else untouched
    mask_turns_for_ai(turns, transcripts)   # what the analysis/chat runners call (gated by settings)

Placeholders are stable within one `PiiContext` (one transcript): the same person is always
`[NAMA_n]`. Precision beats recall on purpose: place names, brands, prices ("Rp 15.000"),
years and a bare "Bu" are never touched. Detectors, strongest first:

    EMAIL > NPWP > NIK > KARTU (Luhn) > TELEPON > TGL_LAHIR > REKENING > ALAMAT > PLAT
    > ISTILAH (project custom terms) > NAMA (speaker names, honorific + Capitalised word)
"""

from __future__ import annotations

import copy
import dataclasses
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

# --- types ---------------------------------------------------------------------------

EMAIL, PHONE, NIK, NPWP = "EMAIL", "TELEPON", "NIK", "NPWP"
ACCOUNT, CARD, ADDRESS, PLATE = "REKENING", "KARTU", "ALAMAT", "PLAT"
DOB, NAME, TERM = "TGL_LAHIR", "NAMA", "ISTILAH"

TYPE_LABELS = {
    EMAIL: "Email", PHONE: "Phone", NIK: "NIK (ID number)", NPWP: "NPWP (tax ID)",
    ACCOUNT: "Bank account", CARD: "Card number", ADDRESS: "Address", PLATE: "Plate number",
    DOB: "Date of birth", NAME: "Person name", TERM: "Project term",
}

_PRIORITY = {EMAIL: 100, NPWP: 95, NIK: 92, CARD: 90, PHONE: 85, DOB: 80, ACCOUNT: 75,
             ADDRESS: 70, PLATE: 60, TERM: 55, NAME: 50}

# --- word lists ---------------------------------------------------------------------------

_HONORIFICS = {"bu", "ibu", "pak", "bapak", "bpk", "mas", "mbak", "mba", "kak", "kakak", "bang", "abang",
               "dik", "adik", "om", "tante", "ny", "nyonya", "tn", "tuan", "sdr", "sdri",
               "dr", "drs", "ir", "prof", "hj", "h"}

# Capitalised words that follow an honorific but are not names, plus places/sentence starters.
_NOT_NAMES = {w.lower() for w in """
Saya Aku Kami Kita Kamu Anda Dia Mereka Yang Dan Atau Tapi Tetapi Jadi Kalau Kalo Jika Karena Nah Ya Iya
Oke Ok Terima Selamat Silakan Silahkan Boleh Bisa Tidak Nggak Enggak Sudah Udah Belum Mau Ada Itu Ini Apa
Siapa Kenapa Bagaimana Gimana Kapan Dimana Dari Untuk Dengan Kemarin Hari Besok Sekarang Tadi Waktu Kota
Negara Rumah Tangga Presiden Menteri Guru Dokter Haji Sekolah Warung Toko Pasar Kantor Hamil Muda Tua Kecil
Besar Baru Lama Tolong Mohon Maaf Permisi Halo Hai Pagi Siang Sore Malam Moderator Responden Peserta
Participant Speaker Interviewer Peneliti Researcher Unknown
The And Please Thanks Thank Hello Yes Not But Because
Jakarta Bandung Surabaya Medan Bali Jawa Indonesia Yogyakarta Semarang Makassar Depok Bekasi Tangerang Bogor
Sumatera Kalimantan Sulawesi Papua Lombok Palembang Malang Solo Denpasar Batam
""".split()}

_GENERIC_SPEAKER = re.compile(
    r"^(?:moderator|mod|interviewer|int|fasilitator|facilitator|pewawancara|peneliti|researcher|host|pemandu|"
    r"asisten.*|r|p|resp(?:onden)?|participant|peserta|speaker|pembicara|narasumber|informan|unknown|guest|"
    r"tamu|notulen|notetaker|observer|pengamat)(?:[\s_\-.]*\d+)?$", re.I)

_PROVINCES = {11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 31, 32, 33, 34, 35, 36, 51, 52, 53, 61, 62, 63, 64,
              65, 71, 72, 73, 74, 75, 76, 81, 82, 91, 92, 93, 94, 95, 96}

_PLATE_AREAS = {"A", "B", "D", "E", "F", "G", "H", "K", "L", "M", "N", "P", "R", "S", "T", "W", "Z",
                "AA", "AB", "AD", "AE", "AG", "BA", "BB", "BD", "BE", "BG", "BH", "BK", "BL", "BM", "BN",
                "BP", "DA", "DB", "DC", "DD", "DE", "DG", "DH", "DK", "DL", "DM", "DN", "DR", "DS", "DT",
                "DW", "EA", "EB", "ED", "KB", "KH", "KT", "KU"}
_UNIT_SUFFIX = {"ML", "KG", "GR", "MG", "CC", "CM", "MM", "KM", "GB", "MB", "KB", "TB", "HP", "PC", "PCS",
                "AM", "PM", "MP", "WIB", "HD", "FPS", "RPM", "LTR", "GM"}

_MONTHS = (r"(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember|"
           r"January|February|March|May|June|July|August|October|December|"
           r"Jan|Feb|Mar|Apr|Jun|Jul|Agu|Ags|Aug|Sep|Sept|Okt|Oct|Nov|Des|Dec)")

# --- regexes ---------------------------------------------------------------------------

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

_NPWP_FMT = re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}(?!\d)")
_NPWP_KW = re.compile(r"(?i)\bNPWP\b[^\d\n]{0,15}(\d[\d .\-]{13,22}\d)")

_LONG_DIGITS = re.compile(r"(?<!\d)\d(?:[ .\-]?\d){14,18}(?!\d)")          # 15-19 digits, loose separators
_GROUPED = re.compile(r"^\d{4}([ .\-])\d{4}\1\d{4}\1\d{1,7}$")
_NIK_KW = re.compile(r"(?i)\b(?:NIK|KTP|e-?KTP|no\.?\s*induk)\b[^\d\n]{0,15}$")

_PHONE_MOBILE = re.compile(
    r"(?<![\w])(?<!\d[.,\-])(?:\+62|62|0)[ .\-]?\(?8\d{1,3}\)?[ .\-]?\d{3,4}[ .\-]?\d{2,5}(?!\d)(?![.\-]\d)")
_PHONE_LANDLINE = re.compile(
    r"(?<![\w])(?<!\d[.,\-])\(?0(?:2[1-9]|[3-7]\d{1,2})\)?[ .\-]\d{3,4}[ .\-]?\d{3,4}(?!\d)(?![.\-]\d)")
_CURRENCY_BEFORE = re.compile(r"(?i)(?:rp\.?|idr|usd|\$)\s*$")

_DATE = (r"(?:\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{1,2}\s+" + _MONTHS + r"\.?\s+\d{4}|"
         + _MONTHS + r"\.?\s+\d{1,2},?\s+\d{4})")
_DOB = re.compile(
    r"(?<!\w)(?i:tanggal\s+lahir|tgl\.?\s*lahir|lahir(?:\s+pada)?(?:\s+tanggal)?|date\s+of\s+birth|dob|"
    r"born(?:\s+on)?|ttl)\b[^\d\n]{0,30}?(?P<date>" + _DATE + r")", re.I)

_ACCOUNT_KW = re.compile(
    r"(?i)(?<!\w)(?:no(?:mor)?\.?\s*)?(?:rek(?:ening)?|account|acc|a/c|bca|bni|bri|mandiri|btn|cimb|permata|"
    r"danamon|bsi|ovo|gopay|dana)\b[^\d\n]{0,25}?(?P<num>\d[\d .\-]{6,20}\d)")

_STREET_STOP = r"(?!(?i:no|nomor|nmr|blok|blk|rt|rw|kel|kelurahan|kec|kecamatan|desa|kab|kabupaten|yang|di|dan|ke|itu|ini|saya|dekat|dari|sama|pas|lalu)\b)"
_STREET_WORD = _STREET_STOP + r"(?:[A-Za-z]{1,3}\.(?=\s)|[\w'\-]+)"
_ADDR_DETAIL = (r"(?:(?i:no|nomor|nmr|blok|blk)\.?\s*[\w/\-]*\d[\w/\-]*"
                r"|(?i:rt)\.?\s*\d{1,3}(?:\s*[/,]?\s*(?i:rw)\.?\s*\d{1,3})?"
                r"|(?i:rw)\.?\s*\d{1,3}"
                r"|(?i:kel|kelurahan|kec|kecamatan|desa)\.?\s+[A-Z][\w'\-]*)")
_ADDRESS = re.compile(
    r"(?<!\w)(?i:jl|jln|jalan)\.?\s+" + _STREET_WORD + r"(?:\s+" + _STREET_WORD + r"){0,4}"
    r"(?:[,\s]+" + _ADDR_DETAIL + r")+")
_RT_RW = re.compile(r"(?<!\w)(?i:rt)\.?\s*\d{1,3}\s*[/,]?\s*(?i:rw)\.?\s*\d{1,3}(?!\d)")

_PLATE_RX = re.compile(r"(?<![\w-])(?P<area>[A-Z]{1,2})\s?(?P<num>\d{1,4})\s?(?P<suf>[A-Z]{1,3})(?![\w-])")
_PLATE_KW = re.compile(r"(?i)(?:plat|nopol|polisi|kendaraan|motor|mobil)\W{0,15}$")

_HONORIFIC_NAME = re.compile(
    r"(?<!\w)(?i:bu|ibu|pak|bapak|bpk|mas|mbak|mba|kak|kakak|bang|abang|dik|adik|om|tante|ny|nyonya|tn|tuan)"
    r"\.?\s+(?P<name>[A-Z][a-zà-ÿ'\-]{2,}(?:\s+[A-Z][a-zà-ÿ'\-]{2,})?)")


# --- data ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    type: str
    start: int            # offsets into the ORIGINAL text
    end: int
    original: str
    placeholder: str


@dataclass
class MaskResult:
    text: str
    findings: list[Finding] = field(default_factory=list)


@dataclass
class TurnScan:
    idx: Any
    result: MaskResult


@dataclass
class _Span:
    start: int
    end: int
    type: str
    ref: int = 0          # person number / term number


@dataclass
class _Person:
    n: int
    aliases: list[str]


def _tokens(name: str) -> list[str]:
    toks = re.findall(r"[^\W\d_][\w'\-]*", name or "")
    return [t for t in toks if t.lower().rstrip(".") not in _HONORIFICS]


def name_from_label(label: Optional[str]) -> Optional[str]:
    """A speaker name/label that is really a person's name ("Ibu Sari"), else None ("Moderator", "R1")."""
    label = (label or "").strip()
    if not label or _GENERIC_SPEAKER.match(label):
        return None
    toks = [t for t in _tokens(label) if len(t) >= 3 and t.lower() not in _NOT_NAMES
            and not _GENERIC_SPEAKER.match(t)]
    return " ".join(toks) or None


class PiiContext:
    """Per-transcript state: who the people are, project terms, placeholder numbering."""

    def __init__(self, names: Iterable[str] = (), terms: Iterable[str] = (),
                 speaker_labels: Optional[dict[str, str]] = None):
        self.persons: list[_Person] = []
        self.terms: list[str] = []
        self.speaker_labels: dict[str, str] = dict(speaker_labels or {})
        self._rx_cache: dict[str, re.Pattern] = {}
        for n in names:
            self.register_name(n)
        for t in terms:
            t = re.sub(r"\s+", " ", (t or "").strip())
            if len(t) >= 2 and t.lower() not in {x.lower() for x in self.terms}:
                self.terms.append(t)

    # -- construction --

    @classmethod
    def from_transcript(cls, transcript, project_terms: Iterable[str] = ()) -> "PiiContext":
        """From an ORM transcript (needs `.segments` and `.speaker_roles`)."""
        from .dialogue import summarize_speakers
        roles = getattr(transcript, "speaker_roles", None) or {}
        speakers = summarize_speakers(transcript.segments, roles)
        names: list[str] = []
        for s in speakers:
            for cand in (s["speaker"], s.get("label")):
                nm = name_from_label(cand)
                if nm:
                    names.append(nm)
        return cls(names, project_terms, speaker_label_map(speakers))

    # -- people --

    def register_name(self, name: str) -> Optional[_Person]:
        toks = [t for t in _tokens(name) if len(t) >= 3 and t.lower() not in _NOT_NAMES]
        if not toks:
            return None
        aliases = [" ".join(toks)] + (toks if len(toks) > 1 else [])
        lowered = {a.lower() for a in aliases}
        for p in self.persons:
            if lowered & {a.lower() for a in p.aliases}:
                for a in aliases:
                    if a.lower() not in {x.lower() for x in p.aliases}:
                        p.aliases.append(a)
                return p
        p = _Person(len(self.persons) + 1, list(dict.fromkeys(aliases)))
        self.persons.append(p)
        return p

    def discover(self, text: str) -> None:
        """Learn names that appear after an honorific ("Bu Sari", "Pak Budi Santoso")."""
        for m in _HONORIFIC_NAME.finditer(text or ""):
            words = m.group("name").split()
            if words[0].lower() in _NOT_NAMES:
                continue
            if len(words) > 1 and words[1].lower() in _NOT_NAMES:
                words = words[:1]
            self.register_name(" ".join(words))

    def _alias_rx(self, alias: str) -> re.Pattern:
        rx = self._rx_cache.get(alias)
        if rx is None:
            if " " in alias:
                body = r"\s+".join(re.escape(w) for w in alias.split())
                rx = re.compile(r"(?<!\w)" + body + r"(?:nya)?(?!\w)", re.I)
            else:
                variants = {alias, alias.title(), alias.upper(), alias.capitalize()}
                body = "|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True))
                rx = re.compile(r"(?<!\w)(?:" + body + r")(?:nya)?(?!\w)")
            self._rx_cache[alias] = rx
        return rx

    def _term_rx(self, term: str) -> re.Pattern:
        key = "\0" + term
        rx = self._rx_cache.get(key)
        if rx is None:
            body = r"\s+".join(re.escape(w) for w in term.split())
            rx = self._rx_cache[key] = re.compile(r"(?<!\w)" + body + r"(?!\w)", re.I)
        return rx

    def placeholder(self, sp: _Span) -> str:
        if sp.type in (NAME, TERM):
            return f"[{sp.type}_{sp.ref}]"
        return f"[{sp.type}]"


def speaker_label_map(speakers: Sequence[dict]) -> dict[str, str]:
    """raw speaker -> masked label: researchers "Moderator" (numbered when several), participants
    "Participant 1.." in order of first appearance."""
    researchers = [s["speaker"] for s in speakers if s["role"] == "researcher"]
    out: dict[str, str] = {}
    for i, spk in enumerate(researchers, start=1):
        out[spk] = "Moderator" if len(researchers) == 1 else f"Moderator {i}"
    n = 0
    for s in speakers:
        if s["role"] != "researcher":
            n += 1
            out[s["speaker"]] = f"Participant {n}"
    return out


# --- validators ---------------------------------------------------------------------------

def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def plausible_nik(d: str) -> bool:
    """16 digits: province code, regency code, birth day (+40 for women) and month all plausible."""
    if len(d) != 16 or not d.isdigit() or int(d[:2]) not in _PROVINCES or d[2:4] == "00":
        return False
    day, month = int(d[6:8]), int(d[8:10])
    return (1 <= day <= 31 or 41 <= day <= 71) and 1 <= month <= 12


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


# --- detectors ---------------------------------------------------------------------------

def _detect_numbers(text: str, out: list[_Span]) -> None:
    for m in _NPWP_FMT.finditer(text):
        out.append(_Span(m.start(), m.end(), NPWP))
    for m in _NPWP_KW.finditer(text):
        if len(_digits(m.group(1))) in (15, 16):
            out.append(_Span(m.start(1), m.end(1), NPWP))

    for m in _LONG_DIGITS.finditer(text):
        raw = m.group(0)
        d = _digits(raw)
        if len(d) == 16:
            grouped_card = bool(_GROUPED.match(raw)) and luhn_ok(d)
            kw = bool(_NIK_KW.search(text[max(0, m.start() - 25):m.start()]))
            if kw or (plausible_nik(d) and not grouped_card):
                out.append(_Span(m.start(), m.end(), NIK))
                continue
        if 15 <= len(d) <= 19 and not d.startswith(("19", "20")) and luhn_ok(d):
            out.append(_Span(m.start(), m.end(), CARD))


def _detect_phones(text: str, out: list[_Span]) -> None:
    for m in _PHONE_MOBILE.finditer(text):
        d = _digits(m.group(0))
        ok = (d.startswith("62") and 11 <= len(d) <= 14) or (d.startswith("0") and 10 <= len(d) <= 13)
        if ok and not _CURRENCY_BEFORE.search(text[max(0, m.start() - 6):m.start()]):
            out.append(_Span(m.start(), m.end(), PHONE))
    for m in _PHONE_LANDLINE.finditer(text):
        if 9 <= len(_digits(m.group(0))) <= 12:
            out.append(_Span(m.start(), m.end(), PHONE))


def _detect_misc(text: str, out: list[_Span]) -> None:
    for m in _EMAIL.finditer(text):
        out.append(_Span(m.start(), m.end(), EMAIL))
    for m in _DOB.finditer(text):
        out.append(_Span(m.start("date"), m.end("date"), DOB))
    for m in _ACCOUNT_KW.finditer(text):
        if 8 <= len(_digits(m.group("num"))) <= 16:
            out.append(_Span(m.start("num"), m.end("num"), ACCOUNT))
    for rx in (_ADDRESS, _RT_RW):
        for m in rx.finditer(text):
            out.append(_Span(m.start(), m.end(), ADDRESS))
    for m in _PLATE_RX.finditer(text):
        if m.group("area") not in _PLATE_AREAS or m.group("suf") in _UNIT_SUFFIX:
            continue
        kw = bool(_PLATE_KW.search(text[max(0, m.start() - 25):m.start()]))
        if len(m.group("num")) >= 3 or kw:
            out.append(_Span(m.start(), m.end(), PLATE))


def _detect_people(text: str, ctx: PiiContext, out: list[_Span]) -> None:
    for i, term in enumerate(ctx.terms, start=1):
        for m in ctx._term_rx(term).finditer(text):
            out.append(_Span(m.start(), m.end(), TERM, i))
    for p in ctx.persons:
        for alias in p.aliases:
            for m in ctx._alias_rx(alias).finditer(text):
                out.append(_Span(m.start(), m.end(), NAME, p.n))


def _resolve(spans: list[_Span]) -> list[_Span]:
    """Drop overlaps: higher priority first, then longer, then earlier."""
    chosen: list[_Span] = []
    for sp in sorted(spans, key=lambda s: (-_PRIORITY[s.type], -(s.end - s.start), s.start)):
        if all(sp.end <= c.start or sp.start >= c.end for c in chosen):
            chosen.append(sp)
    return sorted(chosen, key=lambda s: s.start)


# --- public API ---------------------------------------------------------------------------

def mask_text(text: str, ctx: PiiContext) -> MaskResult:
    text = text or ""
    ctx.discover(text)
    spans: list[_Span] = []
    _detect_misc(text, spans)
    _detect_numbers(text, spans)
    _detect_phones(text, spans)
    _detect_people(text, ctx, spans)
    parts, findings, pos = [], [], 0
    for sp in _resolve(spans):
        ph = ctx.placeholder(sp)
        parts += [text[pos:sp.start], ph]
        findings.append(Finding(sp.type, sp.start, sp.end, text[sp.start:sp.end], ph))
        pos = sp.end
    parts.append(text[pos:])
    return MaskResult("".join(parts), findings)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def _with_text(obj: Any, text: str) -> Any:
    if isinstance(obj, dict):
        return {**obj, "text": text}
    if dataclasses.is_dataclass(obj):
        return dataclasses.replace(obj, text=text)
    clone = copy.copy(obj)
    clone.text = text
    return clone


def scan_turns(turns: Sequence[Any], ctx: PiiContext) -> list[TurnScan]:
    """Findings per turn (turns are dicts or objects with `.idx` and `.text`). Names that show up
    after an honorific anywhere in the transcript are learned first, so numbering is stable."""
    for t in turns:
        ctx.discover(_get(t, "text") or "")
    return [TurnScan(_get(t, "idx"), mask_text(_get(t, "text") or "", ctx)) for t in turns]


def mask_turns(turns: Sequence[Any], ctx: PiiContext) -> list[Any]:
    """Same turns, same order and ids, with `text` masked. Works on dicts, dataclasses and objects."""
    return [_with_text(t, s.result.text) for t, s in zip(turns, scan_turns(turns, ctx))]


def summarize(findings: Iterable[Finding]) -> dict:
    by_type: dict[str, int] = {}
    total = 0
    for f in findings:
        by_type[f.type] = by_type.get(f.type, 0) + 1
        total += 1
    return {"total": total, "by_type": dict(sorted(by_type.items()))}


# --- "mask before AI" ---------------------------------------------------------------------------

def ai_configured(settings=None) -> bool:
    """True when an LLM key for the selected provider exists, i.e. text would leave this server."""
    if settings is None:
        from ...config import settings as settings  # noqa: PLW0127
    provider = (settings.llm_provider or "").strip().lower()
    return bool((provider == "gemini" and settings.gemini_api_key)
                or (provider == "anthropic" and settings.anthropic_api_key))


def project_terms_for(transcript) -> list[str]:
    """Custom terms of the transcript's project, read through the transcript's own DB session."""
    try:
        from sqlalchemy.orm import object_session
        from .models import ProjectPiiTerms
        db = object_session(transcript)
        row = db.get(ProjectPiiTerms, transcript.project_id) if db is not None else None
        return list(row.terms or []) if row else []
    except Exception:  # noqa: BLE001 — masking must never fail because terms could not be read
        return []


def mask_turns_for_ai(turns: Sequence[Any], transcripts: Iterable[Any], *,
                      enabled: Optional[bool] = None, alias_speakers: bool = False) -> list[Any]:
    """Mask the text of analysis `Turn`s before they are sent to an LLM.

    Turns are grouped by `transcript_id`; each transcript gets its own PiiContext (speaker names +
    project terms), so placeholders are consistent within an interview. Turn ids (`transcript_id`,
    `idx`) never change, so citations still resolve; quotes shown to users are read back verbatim from
    the stored transcript and stay unmasked. `enabled=None` follows `settings.mask_pii_for_ai`, and
    nothing is masked when no AI key is configured (no data leaves the server).
    `alias_speakers=True` also swaps `.speaker` for "Participant 1"/"Moderator" (changes participant ids).
    """
    from ...config import settings
    if enabled is None:
        enabled = bool(settings.mask_pii_for_ai) and ai_configured(settings)
    if not enabled:
        return list(turns)
    by_id = {t.id: t for t in transcripts}
    ctxs: dict[str, PiiContext] = {}
    out = []
    for turn in turns:
        tid = _get(turn, "transcript_id")
        tr = by_id.get(tid)
        if tr is None:
            out.append(turn)
            continue
        if tid not in ctxs:
            ctxs[tid] = PiiContext.from_transcript(tr, project_terms_for(tr))
            # learn honorific names from the whole interview, not just the turns passed in
            for seg in tr.segments:
                ctxs[tid].discover(seg.text or "")
        ctx = ctxs[tid]
        masked = _with_text(turn, mask_text(_get(turn, "text") or "", ctx).text)
        if alias_speakers:
            spk = _get(turn, "speaker")
            alias = ctx.speaker_labels.get(spk)
            if alias:
                masked = dataclasses.replace(masked, speaker=alias) if dataclasses.is_dataclass(masked) \
                    else {**masked, "speaker": alias}
        out.append(masked)
    return out
