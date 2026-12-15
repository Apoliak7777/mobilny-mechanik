#!/usr/bin/env python3
"""Výroba webu Mobilný mechanik.

Zo šablón v priečinku sablona/ a z údajov v udaje.json vyrobí stránky do
priečinka docs/, odkiaľ ich zobrazuje GitHub Pages. Stačí Python 3.9 alebo novší,
žiadne ďalšie balíky.

    python3 vyrob.py

Na konci vypíše, ktoré povinné údaje ešte chýbajú. Kým niečo chýba, stránky majú
značku noindex, aby sa web s hranatými zátvorkami nedostal do vyhľadávačov.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

KOREN = Path(__file__).resolve().parent
SABLONY = KOREN / "sablona"
VYSTUP = KOREN / "docs"
STRANKY = ["index.html", "pravne-informacie.html", "404.html"]

# Orgán dozoru podľa § 4 ods. 1 písm. e) zákona č. 22/2004 Z. z.: inšpektorát
# Slovenskej obchodnej inšpekcie podľa kraja (adresy zo soi.sk/kontakt, december 2026).
SOI = {
    "Bratislavský kraj": "Bajkalská 21/A, P. O. BOX č. 5, 820 07 Bratislava",
    "Trnavský kraj": "Pekárska 23, 917 01 Trnava 1",
    "Trenčiansky kraj": "Hurbanova 59, 911 01 Trenčín",
    "Nitriansky kraj": "Staničná 9, P. O. BOX 49A, 950 50 Nitra 1",
    "Žilinský kraj": "Predmestská 71, P. O. BOX B-89, 011 79 Žilina 1",
    "Banskobystrický kraj": "Dolná 46, 974 00 Banská Bystrica 1",
    "Prešovský kraj": "Obrancov mieru 6, 080 01 Prešov 1",
    "Košický kraj": "Vrátna 3, P. O. BOX A-35, 040 65 Košice 1",
}

MESIACE = ["januára", "februára", "marca", "apríla", "mája", "júna", "júla",
           "augusta", "septembra", "októbra", "novembra", "decembra"]


# ---------------------------------------------------------------- šablóny --
# {{ cesta }} vloží text (escapovaný), {{{ cesta }}} vloží HTML bez úprav,
# {% if [not] cesta %} … {% else %} … {% endif %}, {% for x in cesta %} … {% endfor %},
# {% include "_casti/subor.html" %}.

TOKEN = re.compile(r"(\{\{\{.*?\}\}\}|\{\{.*?\}\}|\{%.*?%\})", re.S)


class ChybaSablony(Exception):
    pass


def rozober(text: str, nazov: str) -> list:
    koren: list = []
    zasobnik: list = [{"druh": "koren", "uzly": koren}]
    pozicia = 0
    for zhoda in TOKEN.finditer(text):
        if zhoda.start() > pozicia:
            zasobnik[-1]["uzly"].append({"typ": "text", "text": text[pozicia:zhoda.start()]})
        pozicia = zhoda.end()
        token = zhoda.group(0)
        if token.startswith("{{{"):
            zasobnik[-1]["uzly"].append({"typ": "html", "cesta": token[3:-3].strip()})
        elif token.startswith("{{"):
            zasobnik[-1]["uzly"].append({"typ": "text_z", "cesta": token[2:-2].strip()})
        else:
            prikaz = token[2:-2].strip()
            if prikaz.startswith("if "):
                uzol = {"typ": "if", "vyraz": prikaz[3:].strip(), "ano": [], "nie": []}
                zasobnik[-1]["uzly"].append(uzol)
                zasobnik.append({"druh": "if", "uzly": uzol["ano"], "uzol": uzol})
            elif prikaz == "else":
                vrch = zasobnik.pop()
                if vrch["druh"] != "if":
                    raise ChybaSablony(f"{nazov}: else bez if")
                zasobnik.append({"druh": "else", "uzly": vrch["uzol"]["nie"], "uzol": vrch["uzol"]})
            elif prikaz == "endif":
                if zasobnik.pop()["druh"] not in ("if", "else"):
                    raise ChybaSablony(f"{nazov}: endif bez if")
            elif prikaz.startswith("for "):
                casti = re.fullmatch(r"for (\w+) in ([\w.]+)", prikaz)
                if not casti:
                    raise ChybaSablony(f"{nazov}: zlý for: {prikaz}")
                uzol = {"typ": "for", "premenna": casti[1], "cesta": casti[2], "telo": []}
                zasobnik[-1]["uzly"].append(uzol)
                zasobnik.append({"druh": "for", "uzly": uzol["telo"]})
            elif prikaz == "endfor":
                if zasobnik.pop()["druh"] != "for":
                    raise ChybaSablony(f"{nazov}: endfor bez for")
            elif prikaz.startswith("include "):
                zasobnik[-1]["uzly"].append({"typ": "include", "subor": prikaz[8:].strip().strip("\"'")})
            else:
                raise ChybaSablony(f"{nazov}: neznámy príkaz {{% {prikaz} %}}")
    if pozicia < len(text):
        zasobnik[-1]["uzly"].append({"typ": "text", "text": text[pozicia:]})
    if len(zasobnik) != 1:
        raise ChybaSablony(f"{nazov}: neuzavretý blok {zasobnik[-1]['druh']}")
    return koren


def hodnota(kontext: dict, cesta: str):
    obj = kontext
    for cast in cesta.split("."):
        if isinstance(obj, dict):
            obj = obj.get(cast)
        else:
            return None
        if obj is None:
            return None
    return obj


def pravda(vyraz: str, kontext: dict) -> bool:
    if vyraz.startswith("not "):
        return not pravda(vyraz[4:].strip(), kontext)
    return bool(hodnota(kontext, vyraz))


_nacitane: dict = {}


def sablona(subor: str) -> list:
    if subor not in _nacitane:
        _nacitane[subor] = rozober((SABLONY / subor).read_text(encoding="utf-8"), subor)
    return _nacitane[subor]


def vykresli(uzly: list, kontext: dict) -> str:
    vystup = []
    for uzol in uzly:
        typ = uzol["typ"]
        if typ == "text":
            vystup.append(uzol["text"])
        elif typ in ("text_z", "html"):
            obsah = hodnota(kontext, uzol["cesta"])
            if obsah is None:
                raise ChybaSablony(f"chýba hodnota {uzol['cesta']}")
            obsah = str(obsah)
            vystup.append(html.escape(obsah, quote=True) if typ == "text_z" else obsah)
        elif typ == "if":
            vystup.append(vykresli(uzol["ano"] if pravda(uzol["vyraz"], kontext) else uzol["nie"], kontext))
        elif typ == "for":
            zoznam = hodnota(kontext, uzol["cesta"]) or []
            for i, polozka in enumerate(zoznam):
                vnutri = dict(kontext)
                vnutri[uzol["premenna"]] = polozka
                vnutri["kolo"] = {"cislo": i + 1, "prve": i == 0, "posledne": i == len(zoznam) - 1}
                vystup.append(vykresli(uzol["telo"], vnutri))
        elif typ == "include":
            vystup.append(vykresli(sablona(uzol["subor"]), kontext))
    return "".join(vystup)


# ------------------------------------------------------------------ údaje --

def chyba(nazov: str) -> str:
    """Zástupný text pre chýbajúci údaj (na webe je vidno, čo treba doplniť)."""
    return f"[{nazov}]"


def cislo_telefonu(text: str) -> str:
    """0905 123 456 / +421 905 123 456 → 421905123456 (prázdne, keď to nie je slovenské číslo)."""
    cislice = re.sub(r"\D", "", text or "")
    if cislice.startswith("00"):
        cislice = cislice[2:]
    elif cislice.startswith("0"):
        cislice = "421" + cislice[1:]
    return cislice if re.fullmatch(r"421\d{9}", cislice) else ""


def telefon_na_zobrazenie(cislo: str) -> str:
    # Nedeliteľné medzery: číslo sa nezalomí do dvoch riadkov.
    narodne = "0" + cislo[3:]
    if narodne[1] == "9":
        return f"{narodne[:4]}\u00a0{narodne[4:7]}\u00a0{narodne[7:]}"
    if narodne[1] == "2":
        return f"02/{narodne[2:6]}\u00a0{narodne[6:]}"
    return f"{narodne[:3]}/{narodne[3:6]}\u00a0{narodne[6:]}"


JEDNOPISMENOVE = re.compile(r"(?<!\w)([vkszaouiVKSZAOUI]) ")
JEDNOTKY = re.compile(r"(\d) (?=km\b|€|%|minút\b|rokmi\b)")


def typografia(html_text: str) -> str:
    """Slovenská sadzba v texte medzi značkami: jednopísmenové predložky a spojky ani jednotky
    nezostanú na konci riadka (nedeliteľná medzera). Atribúty značiek sa nemenia."""
    def oprav(zhoda: re.Match) -> str:
        text = JEDNOPISMENOVE.sub("\\1\u00a0", zhoda.group(1))
        return ">" + JEDNOTKY.sub("\\1\u00a0", text) + "<"
    return re.sub(r">([^<]+)<", oprav, html_text)


def json_ld(u: dict, k: dict) -> str:
    """Štruktúrované údaje pre vyhľadávače (schema.org AutoRepair)."""
    data: dict = {
        "@context": "https://schema.org",
        "@type": "AutoRepair",
        "name": "Mobilný mechanik",
        "description": k["seo"]["popis"],
        "url": k["web"]["url"],
        "image": k["web"]["url"] + "og.jpg",
        "logo": k["web"]["url"] + "assets/znak.svg",
        "priceRange": "20 – 80 €",
        "currenciesAccepted": "EUR",
        "paymentAccepted": "Hotovosť, platobná karta",
        "openingHoursSpecification": [{
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": u["otvaracie_hodiny"]["dni"],
            "opens": u["otvaracie_hodiny"]["od"],
            "closes": u["otvaracie_hodiny"]["do"],
        }],
    }
    if k["tel"]["ok"]:
        data["telephone"] = k["tel"]["medzinarodne"]
    if u["prevadzkovatel"].get("obchodne_meno"):
        data["legalName"] = u["prevadzkovatel"]["obchodne_meno"]
    if u["prevadzkovatel"].get("platitel_dph") and u["prevadzkovatel"].get("ic_dph"):
        data["vatID"] = u["prevadzkovatel"]["ic_dph"]
    if k["email"]["ok"]:
        data["email"] = u["email"]
    if u.get("mesto"):
        oblast = [u["mesto"]] + list(u.get("obce_15") or []) + list(u.get("obce_25") or [])
        data["areaServed"] = [{"@type": "City", "name": nazov} for nazov in oblast]
    ponuky = []
    for skupina in u["sluzby"]:
        for p in skupina["polozky"]:
            cena: dict = {"@type": "PriceSpecification", "priceCurrency": "EUR"}
            if p.get("od") and p.get("od") == p.get("do"):
                cena["price"] = p["od"]
            else:
                if p.get("od"):
                    cena["minPrice"] = p["od"]
                if p.get("do"):
                    cena["maxPrice"] = p["do"]
            ponuky.append({
                "@type": "Offer",
                "itemOffered": {"@type": "Service", "name": p["nazov"], "description": p["popis"]},
                "priceSpecification": cena,
            })
    data["hasOfferCatalog"] = {"@type": "OfferCatalog", "name": "Služby a ceny", "itemListElement": ponuky}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def priprav(u: dict) -> tuple[dict, list[str]]:
    chybaju: list[str] = []
    odporucane: list[str] = []
    k: dict = dict(u)

    domena = (u.get("vlastna_domena") or "").strip().strip("/")
    url = f"https://{domena}/" if domena else u["adresa_webu"].rstrip("/") + "/"
    k["web"] = {"url": url, "domena": domena}

    mesto = (u.get("mesto") or "").strip()
    if not mesto:
        odporucane.append("mesto, z ktorého mechanik vyráža (a obce v okolí)")
    k["mesto_text"] = mesto or chyba("mesto")
    # Vety s mestom: kým mesto chýba, web ho vynechá (namiesto hranatých zátvoriek), zoznam chýbajúcich ho hlási ďalej.
    k["mesto_veta"] = {
        "hlavicka": f"{mesto} a okolie" if mesto else "Výjazdový autoservis",
        "uvod": f"Výjazdový automechanik · {mesto} a okolie do 25 km" if mesto else "Výjazdový automechanik · výjazd do 25 km",
        "oblast": (f"{mesto} a obce do 25 km, ďalej po dohode." if mesto else "Obce do 25 km, ďalej po dohode.")
                  + " Za výjazd zaplatíte podľa vzdialenosti.",
        "zona15": f"{mesto} a najbližšie obce" if mesto else "Najbližšie obce",
        "pata": f"Výjazdový servis · {mesto} a okolie" if mesto else "Výjazdový servis do 25 km",
        "titulok": f"Mobilný mechanik {mesto}" if mesto else "Mobilný mechanik",
        "popis": f"pre {mesto} a okolie do 25 km" if mesto else "do 25 km",
    }

    cislo = cislo_telefonu(u.get("telefon", ""))
    if not cislo:
        chybaju.append("telefón (aj na WhatsApp)")
    k["tel"] = {
        "ok": bool(cislo),
        "text": telefon_na_zobrazenie(cislo) if cislo else chyba("telefón"),
        "href": f"tel:+{cislo}" if cislo else "#kontakt",
        "medzinarodne": f"+{cislo}" if cislo else "",
    }
    k["wa"] = {"ok": bool(cislo) and bool(u.get("whatsapp")), "cislo": cislo if u.get("whatsapp") else ""}
    # Priamy odkaz na WhatsApp s pozdravom (úvod, záver a spodná lišta na mobile).
    k["wa"]["odkaz"] = ("https://wa.me/" + cislo + "?text=" + quote("Dobrý deň, potrebujem výjazd mobilného mechanika.")
                        if k["wa"]["ok"] else "#objednavka")

    email = (u.get("email") or "").strip()
    if not email:
        chybaju.append("e-mail")
    k["email"] = {"ok": bool(email), "adresa": email, "text": email or chyba("e-mail"),
                  "href": f"mailto:{email}" if email else "#kontakt"}

    mech = u["mechanik"]
    if not mech.get("meno"):
        odporucane.append("meno mechanika (do časti Kto k vám príde)")
    if not mech.get("prax_rokov"):
        odporucane.append("roky praxe mechanika")
    k["mech"] = {
        "ok": bool(mech.get("meno") and mech.get("prax_rokov")),
        "meno": mech.get("meno") or chyba("meno"),
        "prax": str(mech.get("prax_rokov") or chyba("počet")),
        "fotka": mech.get("fotka") or "",
        "sirka": mech.get("fotka_sirka") or 0,
        "vyska": mech.get("fotka_vyska") or 0,
    }

    p = u["prevadzkovatel"]
    typ = p.get("typ", "")
    sro, fo = typ == "sro", typ == "zivnostnik"
    if not (sro or fo):
        chybaju.append("prevádzkovateľ: firma (s. r. o.) alebo živnostník")
    for kluc, popis in (("obchodne_meno", "obchodné meno alebo meno a priezvisko"),
                        ("sidlo", "sídlo alebo miesto podnikania"),
                        ("ico", "IČO"),
                        ("zapis", "zápis v obchodnom alebo živnostenskom registri")):
        if not p.get(kluc):
            chybaju.append(f"prevádzkovateľ: {popis}")
    if fo and not p.get("bydlisko"):
        chybaju.append("prevádzkovateľ: adresa bydliska (§ 4 ods. 1 písm. a) zák. 22/2004)")
    if p.get("platitel_dph") and not p.get("ic_dph"):
        chybaju.append("prevádzkovateľ: IČ DPH")
    kraj = (u.get("kraj") or "").strip()
    if kraj not in SOI:
        chybaju.append("kraj sídla (kvôli príslušnému inšpektorátu SOI)")
    k["prev"] = {
        "sro": sro,
        "fo": fo,
        "nazov": p.get("obchodne_meno") or chyba("obchodné meno"),
        "sidlo": p.get("sidlo") or chyba("sídlo"),
        "bydlisko": p.get("bydlisko") or chyba("bydlisko"),
        "ico": p.get("ico") or chyba("IČO"),
        "platitel_dph": bool(p.get("platitel_dph")),
        "ic_dph": p.get("ic_dph") or chyba("IČ DPH"),
        "dic": p.get("dic") or "",
        "zapis": p.get("zapis") or chyba("zápis v registri"),
        "cinnost": p.get("cinnost") or "",
        "soi": f"Inšpektorát SOI pre {kraj}, {SOI[kraj]}" if kraj in SOI else chyba("inšpektorát SOI podľa kraja"),
    }
    k["dph_veta"] = ("Ceny sú vrátane DPH, na všetko dostanete doklad." if p.get("platitel_dph")
                     else "Nie som platiteľ DPH, na všetko dostanete doklad.")

    k["uvod_cena"] = u["najcastejsie"][0] if u.get("najcastejsie") else {"nazov": "", "cena": "", "pozn": ""}

    obce_15, obce_25 = list(u.get("obce_15") or []), list(u.get("obce_25") or [])
    k["obce"] = {"je": bool(obce_15 or obce_25), "do15": ", ".join(obce_15), "do25": ", ".join(obce_25)}

    volajte = f" Volajte {telefon_na_zobrazenie(cislo).replace(chr(160), ' ')}." if cislo else ""
    k["seo"] = {
        "titulok": f"{k['mesto_veta']['titulok']} – výjazd k autu, diagnostika, štart",
        "popis": (f"Výjazdový automechanik {k['mesto_veta']['popis']}: naštartovanie vybitého auta 35 € s výjazdom, "
                  f"diagnostika kontrolky, výmena batérie. Cenu poviem vopred do telefónu.{volajte}"),
    }
    k["hodiny"] = u["otvaracie_hodiny"]
    k["hodiny_dni"] = ",".join(str(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"].index(d) + 1)
                               for d in u["otvaracie_hodiny"]["dni"])

    dnes = dt.date.today()
    k["rok"] = dnes.year
    k["dnes"] = f"{dnes.day}. {MESIACE[dnes.month - 1]} {dnes.year}"
    # Indexovanie: len keď sú všetky údaje, ktoré chce § 4 ods. 1 zák. 22/2004 (odporúčané ho neblokujú).
    k["kompletne"] = not chybaju
    k["odporucane"] = odporucane
    k["jsonld"] = json_ld(u, k)

    otisk = hashlib.sha1()
    for subor in ("assets/styl.css", "assets/web.js"):
        otisk.update((VYSTUP / subor).read_bytes())
    k["verzia"] = otisk.hexdigest()[:8]
    return k, chybaju


# ----------------------------------------------------------------- výroba --

def main() -> int:
    udaje = json.loads((KOREN / "udaje.json").read_text(encoding="utf-8"))
    kontext, chybaju = priprav(udaje)

    url = kontext["web"]["url"]
    # Cesty na stránkach: úvod a právne informácie používajú relatívne odkazy (fungujú na github.io
    # aj na vlastnej doméne), 404 sa zobrazuje na ľubovoľnej adrese, preto má všetky odkazy úplné.
    nastavenia = {
        "index.html": {"zdroj": "", "koren": "", "domov": "./", "odkaz": ""},
        "pravne-informacie.html": {"zdroj": "", "koren": "", "domov": "./", "odkaz": "./"},
        "404.html": {"zdroj": url, "koren": url, "domov": url, "odkaz": url},
    }
    for stranka in STRANKY:
        text = typografia(vykresli(sablona(stranka), dict(kontext, stranka=nastavenia[stranka])))
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        (VYSTUP / stranka).write_text(text, encoding="utf-8")

    (VYSTUP / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {url}sitemap.xml\n", encoding="utf-8")
    dnes = dt.date.today().isoformat()
    (VYSTUP / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{url}</loc><lastmod>{dnes}</lastmod></url>\n"
        f"  <url><loc>{url}pravne-informacie.html</loc><lastmod>{dnes}</lastmod></url>\n"
        "</urlset>\n", encoding="utf-8")

    cname = VYSTUP / "CNAME"
    domena = kontext["web"]["domena"]
    if domena:
        cname.write_text(domena + "\n", encoding="utf-8")
    elif cname.exists():
        print(f"POZOR: v udaje.json nie je vlastna_domena, ale docs/CNAME existuje ({cname.read_text().strip()}). "
              "Nechávam ho tak – ak sa má doména naozaj odpojiť, zmaž ho ručne.")

    print(f"Hotovo: {', '.join(STRANKY)}, robots.txt, sitemap.xml" + (", CNAME" if domena else "") + f" → {VYSTUP}")
    print(f"Adresa webu: {url}")
    if chybaju:
        print(f"\nChýba {len(chybaju)} povinných údajov podľa § 4 zák. 22/2004 (web má zatiaľ noindex):")
        for polozka in chybaju:
            print(f"  - {polozka}")
    else:
        print("Všetky povinné údaje podľa § 4 zák. 22/2004 sú vyplnené, web sa môže indexovať.")
    if kontext["odporucane"]:
        print(f"\nOdporúčané doplniť ({len(kontext['odporucane'])}, indexovanie neblokujú):")
        for polozka in kontext["odporucane"]:
            print(f"  - {polozka}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ChybaSablony as e:
        print(f"Chyba v šablóne: {e}", file=sys.stderr)
        sys.exit(1)
