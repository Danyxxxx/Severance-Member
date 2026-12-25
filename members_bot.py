#!/usr/bin/env python3
"""
SeveranceRP - Bot esportatore automatico membri & ruoli Discord (v2.0).

Funzionalita':
- Legge tutti i ruoli configurati del server Discord (Owner, Co-Owner, Admin, Lead Developer,
  Developer, Moderatore, Game Master, Builder, Helper, STAFF, Server Booster, Membro) gestendo
  automaticamente emoji e font speciali nei nomi.
- Conta i membri totali, online in tempo reale, staff, booster e community.
- Esclude automaticamente bot, ruolo "BOT", "Staff Access", "." e "No Crediti".
- Genera un members.json retrocompatibile con sezioni ordinate per ruolo e colori esadecimali.
- Supporta l'aggiornamento AUTOMATICO su GitHub (via GitHub API o git push) oppure tramite
  GitHub Actions ogni 15 minuti (vedi github-workflow/update-members.yml), e un server HTTP
  integrato con supporto ETag.

Zero dipendenze esterne: usa solo la libreria standard di Python 3.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

API = os.environ.get("DISCORD_API_BASE", "https://discord.com/api/v10").rstrip("/")
GITHUB_API = "https://api.github.com"
USER_AGENT = "DiscordBot (https://severancerp.it, 2.0)"
HERE = os.path.dirname(os.path.abspath(__file__))

# Gerarchia predefinita allineata ai ruoli del server Discord SeveranceRP
DEFAULT_STAFF_ROLES = [
    {"id": "owner",          "match": ["owner", "fondatore", "founder"],         "title": "OWNER",          "color": "#E91E63"},
    {"id": "co_owner",       "match": ["co-owner", "co owner", "coowner"],       "title": "CO-OWNER",       "color": "#F1C40F"},
    {"id": "admin",          "match": ["admin", "amministratore"],               "title": "ADMIN",          "color": "#E74C3C"},
    {"id": "lead_developer", "match": ["lead developer", "lead dev"],            "title": "LEAD DEVELOPER", "color": "#F39C12"},
    {"id": "developer",      "match": ["developer", "dev"],                      "title": "DEVELOPER",      "color": "#2ECC71"},
    {"id": "moderatore",     "match": ["moderatore", "mod"],                     "title": "MODERATORI",     "color": "#3498DB"},
    {"id": "game_master",    "match": ["game master", "gm"],                     "title": "GAME MASTER",    "color": "#27AE60"},
    {"id": "builder",        "match": ["builder", "costruttore"],                "title": "BUILDER",        "color": "#F1C40F"},
    {"id": "helper",         "match": ["helper"],                                "title": "HELPER",         "color": "#1ABC9C"},
    {"id": "staff",          "match": ["staff"],                                 "title": "STAFF",          "color": "#E91E63"},
]

DEFAULTS = {
    "guild_id": "",
    "bot_token": "",
    "staff_roles": DEFAULT_STAFF_ROLES,
    "booster_role_names": ["Server Booster", "Booster"],
    "booster_role_id": "",
    "member_role_name": "Membro",
    "member_role_id": "",
    "include_all_humans_if_no_member_role": False,
    "exclude_role_names": ["No Crediti", "BOT", "Staff Access", "."],
    "exclude_role_ids": [],
    "exclude_names": [],
    "announcements": [],
    "output_path": "members.json",
    "refresh_minutes": 5,
    "max_names": 2000,
    "serve_port": 0,
    "serve_bind": "0.0.0.0",
    # Auto-aggiornamento opzionale su GitHub (via API REST - nessuna installazione di git richiesta)
    "github_repo": "Danyxxxx/Severance-Member",
    "github_branch": "main",
    "github_path": "members.json",
    "github_token": "",
    # Oppure auto-push con git locale se il file si trova in una repo clonata
    "git_auto_push": False,
}

# Mappa per font speciali Discord (omoglifi cirillici, greci, IPA, simboli, Cherokee, ecc.)
FANCY_MAP = {
    "ᴀ": "A", "ᴬ": "A", "ᵃ": "a", "ɑ": "a", "α": "a", "а": "a", "ɐ": "a", "ɒ": "a", "Α": "A", "А": "A", "₳": "A", "Ꮧ": "a", "λ": "a", "Λ": "A", "∆": "A", "Δ": "A",
    "ʙ": "B", "ᴮ": "B", "ᵇ": "b", "ɓ": "b", "β": "b", "в": "b", "В": "B", "Β": "B", "ƀ": "b", "ƃ": "b", "þ": "b", "Þ": "B", "฿": "B", "Ᏸ": "b", "Б": "B", "б": "b",
    "ᴄ": "C", "ᶜ": "c", "ƈ": "c", "Ƈ": "C", "ȼ": "c", "Ȼ": "C", "с": "c", "С": "C", "¢": "c", "ς": "c", "ҫ": "c", "匚": "C", "Ꮯ": "c", "ʗ": "c",
    "ᴅ": "D", "ᴰ": "D", "ᵈ": "d", "ɗ": "d", "ɖ": "d", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D", "∂": "d", "Ԁ": "d", "ԁ": "d", "Ꮷ": "d", "Ꮄ": "d",
    "ᴇ": "E", "ᴱ": "E", "ᵉ": "e", "ҽ": "e", "Ҽ": "E", "ҿ": "e", "Ҿ": "E", "є": "e", "Є": "E", "е": "e", "Е": "E", "ё": "e", "Ё": "E", "ɛ": "e", "ɜ": "e", "ɘ": "e", "ə": "e", "Ε": "E", "Ξ": "E", "ξ": "e", "€": "E", "Ꮛ": "e", "℮": "e",
    "ꜰ": "F", "ᶠ": "f", "ƒ": "f", "Ƒ": "F", "ɟ": "f", "ғ": "f", "Ғ": "F", "Φ": "F", "φ": "f", "Ꮀ": "f", "ϝ": "f",
    "ɢ": "G", "ᴳ": "G", "ᵍ": "g", "ɠ": "g", "ɡ": "g", "ǥ": "g", "Ǥ": "G", "Ԍ": "G", "ԍ": "g", "Ꮆ": "g", "ʛ": "G",
    "ʜ": "H", "ᴴ": "H", "ʰ": "h", "ɦ": "h", "ɧ": "h", "ħ": "h", "Ħ": "H", "н": "h", "Н": "H", "Η": "H", "η": "h", "Һ": "h", "һ": "h", "Ꮵ": "h", "Ꮒ": "h", "ћ": "h",
    "ɪ": "I", "ᴵ": "I", "ⁱ": "i", "ɨ": "i", "ɩ": "i", "і": "i", "І": "I", "ї": "i", "Ї": "I", "ι": "i", "Ι": "I", "ı": "i", "İ": "I", "ӏ": "i", "Ӏ": "I", "Ꭵ": "i",
    "ᴊ": "J", "ᴶ": "J", "ʲ": "j", "ʝ": "j", "ј": "j", "Ј": "J", "ȷ": "j", "Ꮰ": "j", "נ": "j",
    "ᴋ": "K", "ᴷ": "K", "ᵏ": "k", "ƙ": "k", "Ƙ": "K", "κ": "k", "Κ": "K", "к": "k", "К": "K", "ќ": "k", "қ": "k", "ҝ": "k", "ĸ": "k", "Ꮶ": "k",
    "ʟ": "L", "ᴸ": "L", "ˡ": "l", "ł": "l", "Ł": "L", "Ɩ": "L", "ɭ": "l", "ɬ": "l", "ɮ": "l", "ŀ": "l", "£": "L", "Ꮮ": "l", "ℓ": "l",
    "ᴍ": "M", "ᴹ": "M", "ᵐ": "m", "ɱ": "m", "м": "m", "М": "M", "Μ": "M", "μ": "m", "Ꮇ": "m",
    "ɴ": "N", "ᴺ": "N", "ⁿ": "n", "ɲ": "n", "ɳ": "n", "ŋ": "n", "Ŋ": "N", "и": "n", "И": "N", "й": "n", "ν": "n", "Ν": "N", "₪": "n", "Ꮑ": "n", "П": "N", "п": "n",
    "ᴏ": "O", "ᴼ": "O", "ᵒ": "o", "о": "o", "О": "O", "ο": "o", "Ο": "O", "σ": "o", "ø": "o", "Ø": "O", "ɵ": "o", "ɔ": "o", "θ": "o", "Θ": "O", "Ф": "O", "ф": "o", "Ꭴ": "o", "¤": "o",
    "ᴘ": "P", "ᴾ": "P", "ᵖ": "p", "ƥ": "p", "Ƥ": "P", "р": "p", "Р": "P", "ρ": "p", "Ρ": "P", "ҏ": "p", "Ҏ": "P", "Ꮲ": "p",
    "ꞯ": "Q", "ᵠ": "q", "ɋ": "q", "Ɋ": "Q", "ʠ": "q", "Ԛ": "Q", "ԛ": "q", "ℚ": "Q",
    "ʀ": "R", "ᴿ": "R", "ʳ": "r", "ɾ": "r", "ɽ": "r", "ɼ": "r", "ɹ": "r", "ɻ": "r", "я": "r", "Я": "R", "г": "r", "Г": "R", "Ꮢ": "r", "ʁ": "R",
    "ꜱ": "S", "ˢ": "s", "ʂ": "s", "ѕ": "s", "Ѕ": "S", "§": "S", "$": "S", "Ꮥ": "s", "Ꮪ": "s",
    "ᴛ": "T", "ᵀ": "T", "ᵗ": "t", "ƭ": "t", "Ƭ": "T", "ʈ": "t", "т": "t", "Т": "T", "τ": "t", "Τ": "T", "ŧ": "t", "Ŧ": "T", "†": "t", "Ꮖ": "t", "七": "t",
    "ᴜ": "U", "ᵁ": "U", "ᵘ": "u", "υ": "u", "ʊ": "u", "ц": "u", "Ц": "U", "µ": "u", "Ա": "U", "Ս": "U", "Ꮼ": "u", "Ʉ": "U",
    "ᴠ": "V", "ⱽ": "V", "ᵛ": "v", "ʋ": "v", "ʌ": "v", "ѵ": "v", "Ѵ": "V", "Ꮙ": "v",
    "ᴡ": "W", "ᵂ": "W", "ʷ": "w", "ɯ": "w", "ω": "w", "Ω": "W", "ш": "w", "Ш": "W", "щ": "w", "Щ": "W", "ѡ": "w", "Ѡ": "W", "Ꮗ": "w",
    "ˣ": "x", "х": "x", "Х": "X", "χ": "x", "Χ": "X", "ж": "x", "Ж": "X", "×": "x", "𝕏": "X",
    "ʏ": "Y", "ʸ": "y", "ƴ": "y", "Ƴ": "Y", "у": "y", "У": "Y", "ү": "y", "Ү": "Y", "ұ": "y", "Ұ": "Y", "γ": "y", "Υ": "Y", "¥": "Y", "ʎ": "y", "Ꭹ": "y",
    "ᴢ": "Z", "ᶻ": "z", "ƶ": "z", "Ƶ": "Z", "ʐ": "z", "ʑ": "z", "ζ": "z", "Ζ": "Z", "З": "Z", "з": "z", "ፚ": "z",
    "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ß": "ss",
}

for _i in range(26):
    _ch = chr(ord("A") + _i)
    FANCY_MAP[chr(0x1F170 + _i)] = _ch
    FANCY_MAP[chr(0x1F150 + _i)] = _ch
    FANCY_MAP[chr(0x1F1E6 + _i)] = _ch
    FANCY_MAP[chr(0x1F130 + _i)] = _ch

PAT_UNI_LETTER = re.compile(
    r"\b(?:LATIN|MATHEMATICAL|SQUARED|CIRCLED|NEGATIVE|REGIONAL INDICATOR|PARENTHESIZED|FULLWIDTH)\b"
    r".*?\b(?:LETTER\s+|CAPITAL\s+|SMALL\s+|DIGIT\s+)+([A-Z0-9])\b"
)


class BotError(Exception):
    pass


def load_config(path):
    cfg = dict(DEFAULTS)
    if not os.path.isabs(path):
        path = os.path.join(HERE, path)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            if isinstance(loaded, dict):
                cfg.update(loaded)
    else:
        print("Nota: %s non esiste, uso variabili d'ambiente e valori di default." % path)
    cfg["guild_id"] = str(os.environ.get("DISCORD_GUILD_ID") or cfg["guild_id"]).strip()
    cfg["bot_token"] = (os.environ.get("DISCORD_BOT_TOKEN") or cfg["bot_token"] or "").strip()
    cfg["github_token"] = (os.environ.get("GITHUB_TOKEN") or cfg.get("github_token") or "").strip()
    cfg["github_repo"] = (os.environ.get("GITHUB_REPO") or cfg.get("github_repo") or "").strip()
    if not os.path.isabs(cfg["output_path"]):
        cfg["output_path"] = os.path.join(HERE, cfg["output_path"])
    return cfg


def api_get(path, token, retries=5):
    url = API + path
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={
            "Authorization": "Bot " + token,
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 429:
                try:
                    wait = float(json.loads(body).get("retry_after", 1.0))
                except Exception:
                    wait = float(e.headers.get("Retry-After", "1") or 1)
                print("Limite di richieste Discord, aspetto %.1fs..." % wait)
                time.sleep(wait + 0.25)
                continue
            if e.code >= 500:
                time.sleep(1.5 * (attempt + 1))
                continue
            if e.code == 401:
                raise BotError("Token non valido (401). Controlla DISCORD_BOT_TOKEN / bot_token.")
            if e.code in (403, 404):
                raise BotError(
                    "Discord ha risposto %d: %s\n"
                    "Controlla che: (1) il bot sia nel server, (2) guild_id sia l'ID del server, "
                    "(3) nel Developer Portal sia attivo 'SERVER MEMBERS INTENT'." % (e.code, body))
            raise BotError("Errore Discord %d: %s" % (e.code, body))
        except urllib.error.URLError:
            time.sleep(1.5 * (attempt + 1))
    raise BotError("Discord non raggiungibile dopo %d tentativi." % retries)


def fetch_guild_info(cfg):
    try:
        return api_get("/guilds/%s?with_counts=true" % cfg["guild_id"], cfg["bot_token"])
    except BotError:
        return {}


def fetch_roles(cfg):
    return api_get("/guilds/%s/roles" % cfg["guild_id"], cfg["bot_token"])


def fetch_members(cfg):
    members = []
    after = "0"
    while True:
        batch = api_get("/guilds/%s/members?limit=1000&after=%s" % (cfg["guild_id"], after), cfg["bot_token"])
        members.extend(batch)
        if len(batch) < 1000:
            break
        after = max((m["user"]["id"] for m in batch), key=int)
    return members


def _char_to_ascii(ch):
    if ord(ch) < 128:
        return ch
    if ch in FANCY_MAP:
        return FANCY_MAP[ch]
    uname = unicodedata.name(ch, "")
    m = PAT_UNI_LETTER.search(uname)
    if m:
        letter = m.group(1)
        if "SMALL" in uname and "SMALL CAPITAL" not in uname:
            return letter.lower()
        return letter
    return ch


def normalize_role_key(name):
    """Pulisce il nome del ruolo da emoji, simboli e spazi extra per un matching affidabile."""
    if not name:
        return ""
    raw = unicodedata.normalize("NFKD", str(name))
    out = []
    for ch in raw:
        if unicodedata.category(ch).startswith("M"):
            continue
        mapped = _char_to_ascii(ch)
        for c in mapped:
            if c.isalnum() or c in "- ":
                out.append(c.lower())
    return re.sub(r"\s+", " ", "".join(out)).strip()


def role_color_hex(discord_color, fallback):
    if isinstance(discord_color, int) and discord_color > 0:
        return "#%06X" % (discord_color & 0xFFFFFF)
    return fallback


def sanitize(raw):
    if not raw:
        return ""
    s = unicodedata.normalize("NFKD", raw)
    out = []
    last_space = True
    for ch in s:
        if unicodedata.category(ch).startswith("M"):
            continue
        mapped = _char_to_ascii(ch)
        for c in mapped:
            if ("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_.-'":
                out.append(c)
                last_space = False
            elif c in " \t" and not last_space:
                out.append(" ")
                last_space = True
        if len(out) >= 24:
            break
    return "".join(out).strip()


def display_name(member):
    user = member.get("user") or {}
    fallback = ""
    for cand in (member.get("nick"), user.get("global_name"), user.get("username")):
        if not cand:
            continue
        clean = sanitize(cand)
        if not clean:
            continue
        if not fallback:
            fallback = clean
        orig_alnum = sum(1 for c in cand if c.isalnum() or c in FANCY_MAP)
        kept_alnum = sum(1 for c in clean if c.isalnum())
        if orig_alnum >= 3 and (kept_alnum < 2 or kept_alnum < orig_alnum * 0.5):
            continue
        return clean
    return fallback


def find_matching_role_ids(roles, match_names, explicit_id=""):
    matched = set()
    if explicit_id and str(explicit_id).strip():
        matched.add(str(explicit_id).strip())
    norm_targets = {normalize_role_key(x) for x in (match_names or []) if normalize_role_key(x)}
    raw_targets = {str(x).strip().casefold() for x in (match_names or []) if str(x).strip()}
    for r in roles:
        r_raw = str(r.get("name", "")).strip().casefold()
        r_norm = normalize_role_key(r.get("name", ""))
        if r_raw in raw_targets or (r_norm and r_norm in norm_targets):
            matched.add(str(r["id"]))
    return matched


def build_payload(cfg):
    guild_info = fetch_guild_info(cfg)
    roles = fetch_roles(cfg)
    role_by_id = {str(r["id"]): r for r in roles}

    # Ruoli di esclusione (es. "No Crediti", "BOT"); ruoli tecnici come "Staff Access" o "."
    # non compaiono comunque come sezioni e non devono mai nascondere uno staffer o un membro.
    technical_role_ids = find_matching_role_ids(roles, ["Staff Access", "."])
    exclude_ids = set(str(x).strip() for x in (cfg.get("exclude_role_ids") or []) if str(x).strip())
    exclude_ids |= find_matching_role_ids(roles, cfg.get("exclude_role_names") or [])
    hard_exclude_ids = exclude_ids - technical_role_ids
    exclude_names = {str(n).strip().casefold() for n in (cfg.get("exclude_names") or []) if str(n).strip()}

    # Ruolo Membro community
    member_role_ids = find_matching_role_ids(
        roles, [cfg.get("member_role_name") or "Membro"], cfg.get("member_role_id") or ""
    )

    # Ruolo Server Booster
    booster_role_ids = find_matching_role_ids(
        roles, cfg.get("booster_role_names") or ["Server Booster"], cfg.get("booster_role_id") or ""
    )
    # Rileva automaticamente il ruolo Nitro Booster nativo di Discord (tags.premium_subscriber)
    for r in roles:
        tags = r.get("tags") or {}
        if "premium_subscriber" in tags:
            booster_role_ids.add(str(r["id"]))

    # Configurazione sezioni staff in ordine gerarchico
    staff_specs = []
    for spec in (cfg.get("staff_roles") or DEFAULT_STAFF_ROLES):
        rids = find_matching_role_ids(roles, spec.get("match") or [spec.get("title", "")], spec.get("role_id") or "")
        # Usa il colore del ruolo Discord se definito, altrimenti fallback
        color = spec.get("color") or "#D81B5E"
        for rid in rids:
            if rid in role_by_id and role_by_id[rid].get("color", 0):
                color = role_color_hex(role_by_id[rid]["color"], color)
                break
        staff_specs.append({
            "id": spec.get("id") or normalize_role_key(spec.get("title", "staff")),
            "title": spec.get("title") or "STAFF",
            "color": color,
            "role_ids": rids,
            "members": [],
            "seen": set(),
        })

    all_members = fetch_members(cfg)
    max_names = max(1, int(cfg.get("max_names") or 2000))
    include_all_humans = bool(cfg.get("include_all_humans_if_no_member_role", False))

    human_count = 0
    staff_seen = set()
    boosters = []
    booster_seen = set()
    community = []
    community_seen = set()

    for m in all_members:
        user = m.get("user") or {}
        if user.get("bot"):
            continue
        rids = {str(x) for x in (m.get("roles") or [])}
        # Conta comunque l'umano nei totali (salvo che abbia un ruolo di esclusione come BOT / No Crediti)
        if rids & hard_exclude_ids:
            continue
        human_count += 1

        name = display_name(m)
        if not name or name.casefold() in exclude_names:
            continue
        key = name.casefold()

        # 1. Verifica ruolo Server Booster (anche via premium_since nativo Discord!)
        is_booster = bool(rids & booster_role_ids) or bool(m.get("premium_since"))
        if is_booster and key not in booster_seen:
            booster_seen.add(key)
            boosters.append(name)

        # 2. Assegna al ruolo staff PIU' ALTO (zero duplicati tra sezioni staff)
        assigned_staff = False
        for spec in staff_specs:
            if spec["role_ids"] and (rids & spec["role_ids"]):
                if key not in spec["seen"]:
                    spec["seen"].add(key)
                    spec["members"].append(name)
                staff_seen.add(key)
                assigned_staff = True
                break

        if assigned_staff:
            continue

        # 3. Altrimenti membro della community (ruolo Membro)
        has_member_role = bool(rids & member_role_ids) if member_role_ids else include_all_humans
        if has_member_role or (include_all_humans and not rids):
            if key not in community_seen:
                community_seen.add(key)
                community.append(name)

    sections = []
    for spec in staff_specs:
        if spec["members"]:
            spec["members"].sort(key=lambda n: n.casefold())
            sections.append({
                "id": spec["id"],
                "title": spec["title"],
                "color": spec["color"],
                "count": len(spec["members"]),
                "members": spec["members"][:max_names],
            })

    if boosters:
        boosters.sort(key=lambda n: n.casefold())
        sections.append({
            "id": "booster",
            "title": "SERVER BOOSTER",
            "color": "#F47FFF",
            "count": len(boosters),
            "members": boosters[:max_names],
        })

    community.sort(key=lambda n: n.casefold())
    community = community[:max_names]

    online_count = int(guild_info.get("approximate_presence_count") or 0)
    approx_total = int(guild_info.get("approximate_member_count") or 0)
    guild_name = str(guild_info.get("name") or "SeveranceRP")

    total_credited = len(staff_seen | community_seen | booster_seen)

    payload = {
        "updated": int(time.time()),
        "guild": guild_name,
        "role": cfg.get("member_role_name") or "Membro",
        "total_members": max(human_count, total_credited),
        "discord_total_with_bots": approx_total if approx_total > 0 else len(all_members),
        "online_members": online_count,
        "staff_count": len(staff_seen),
        "booster_count": len(boosters),
        "community_count": len(community),
        "count": total_credited,
        "sections": sections,
        "members": community,
    }
    announcements = cfg.get("announcements") or []
    if announcements:
        payload["announcements"] = announcements
    return payload


def content_signature(payload):
    """Hash stabile ignorando solo il timestamp 'updated' per evitare commit inutili su GitHub."""
    clone = dict(payload)
    clone.pop("updated", None)
    raw = json.dumps(clone, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def write_output(cfg, payload):
    out_path = cfg["output_path"]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    changed = True
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                old = json.load(f)
            if isinstance(old, dict) and content_signature(old) == content_signature(payload):
                return False
        except Exception:
            pass

    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, out_path)
    return changed


def push_to_github_api(cfg, payload):
    """Aggiorna automaticamente members.json su GitHub tramite REST API (zero dipendenze)."""
    token = cfg.get("github_token") or ""
    repo = cfg.get("github_repo") or ""
    if not token or not repo or "/" not in repo:
        return False

    branch = cfg.get("github_branch") or "main"
    gh_path = (cfg.get("github_path") or "members.json").lstrip("/")
    url = "%s/repos/%s/contents/%s?ref=%s" % (GITHUB_API, repo, gh_path, branch)
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }

    sha = None
    remote_sig = None
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            sha = info.get("sha")
            raw_b64 = info.get("content", "")
            if raw_b64:
                old_obj = json.loads(base64.b64decode(raw_b64).decode("utf-8"))
                if isinstance(old_obj, dict):
                    remote_sig = content_signature(old_obj)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print("GitHub GET avviso (%d): %s" % (e.code, e.read().decode("utf-8", "replace")[:200]))
            return False
    except Exception as e:
        print("GitHub GET errore: %r" % (e,))
        return False

    if remote_sig and remote_sig == content_signature(payload):
        return False

    body_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    put_body = {
        "message": "Auto-update Discord members (%d totali, %d staff, %d community)" % (
            payload["total_members"], payload["staff_count"], payload["community_count"]
        ),
        "content": base64.b64encode(body_text.encode("utf-8")).decode("ascii"),
        "branch": branch,
    }
    if sha:
        put_body["sha"] = sha

    put_url = "%s/repos/%s/contents/%s" % (GITHUB_API, repo, gh_path)
    put_headers = dict(headers)
    put_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(put_url, data=json.dumps(put_body).encode("utf-8"), headers=put_headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status in (200, 201):
                print("[%s] Aggiornato GitHub %s/%s (%s)" % (time.strftime("%H:%M:%S"), repo, gh_path, branch))
                return True
    except urllib.error.HTTPError as e:
        print("GitHub PUT errore (%d): %s" % (e.code, e.read().decode("utf-8", "replace")[:300]))
    except Exception as e:
        print("GitHub PUT errore: %r" % (e,))
    return False


def push_with_local_git(cfg):
    if not cfg.get("git_auto_push"):
        return
    work_dir = os.path.dirname(os.path.abspath(cfg["output_path"]))
    try:
        subprocess.run(["git", "add", os.path.basename(cfg["output_path"])], cwd=work_dir, check=True, capture_output=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=work_dir)
        if diff.returncode != 0:
            subprocess.run(["git", "commit", "-m", "Auto-update members.json"], cwd=work_dir, check=True, capture_output=True)
            subprocess.run(["git", "push"], cwd=work_dir, check=True, capture_output=True)
            print("[%s] git push completato" % time.strftime("%H:%M:%S"))
    except Exception as e:
        print("git_auto_push avviso: %r" % (e,))


def serve(cfg):
    path = cfg["output_path"]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] not in ("/", "/members.json"):
                self.send_error(404)
                return
            try:
                with open(path, "rb") as f:
                    body = f.read()
            except OSError:
                self.send_error(503, "members.json non ancora generato")
                return
            etag = '"%s"' % hashlib.md5(body).hexdigest()
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("ETag", etag)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    srv = HTTPServer((cfg["serve_bind"], int(cfg["serve_port"])), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("Server HTTP attivo su http://%s:%s/members.json" % (cfg["serve_bind"], cfg["serve_port"]))


def run_once(cfg, force_push=False):
    payload = build_payload(cfg)
    changed = write_output(cfg, payload)
    summary = ", ".join("%s:%d" % (s["title"], s["count"]) for s in payload["sections"])
    print("[%s] %d umani | %d online | Staff (%s) | Community:%d -> %s" % (
        time.strftime("%H:%M:%S"),
        payload["total_members"],
        payload["online_members"],
        summary or "nessuno",
        payload["community_count"],
        cfg["output_path"],
    ))
    if changed or force_push:
        push_to_github_api(cfg, payload)
        push_with_local_git(cfg)


def main():
    ap = argparse.ArgumentParser(description="Bot SeveranceRP: esporta ruoli e membri Discord per il Menu 3D")
    ap.add_argument("--config", default="bot_config.json")
    ap.add_argument("--once", action="store_true", help="esegue una sola volta ed esce")
    ap.add_argument("--force-push", action="store_true", help="forza l'upload su GitHub anche se identico")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if not cfg["bot_token"]:
        sys.exit("Manca il token: imposta DISCORD_BOT_TOKEN oppure bot_token in bot_config.json")
    if not re.fullmatch(r"\d{15,25}", cfg["guild_id"]):
        sys.exit("guild_id non valido: deve essere l'ID numerico del server.")

    try:
        run_once(cfg, force_push=args.force_push)
    except BotError as e:
        sys.exit("ERRORE: %s" % e)

    if args.once:
        return
    if int(cfg["serve_port"]) > 0:
        serve(cfg)

    every = max(1, int(cfg["refresh_minutes"])) * 60
    print("Aggiornamento automatico attivo ogni %d minuti (Ctrl+C per fermare)." % max(1, int(cfg["refresh_minutes"])))
    while True:
        time.sleep(every)
        try:
            run_once(cfg)
        except BotError as e:
            print("ERRORE (riprovo tra 60s, il file precedente resta valido): %s" % e)
            time.sleep(60)
        except Exception as e:
            print("Errore imprevisto (riprovo tra 60s): %r" % (e,))
            time.sleep(60)


if __name__ == "__main__":
    main()
