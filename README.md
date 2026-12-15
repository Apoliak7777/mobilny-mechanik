# Mobilný mechanik – web

Web výjazdového servisu Mobilný mechanik: služby a ceny, oblasť výjazdov, objednávka
cez WhatsApp, SMS alebo e-mail a právne informácie. Statický web bez servera a bez
databázy, zobrazuje ho GitHub Pages z priečinka `docs/`.

## Údaje a texty

Všetko, čo sa na webe mení, je v súbore `udaje.json`: mesto, telefón, e-mail,
prevádzkovateľ (obchodné meno, sídlo, IČO, zápis v registri), ceny, služby a otázky.
Po zmene spusti:

    python3 vyrob.py

Skript poskladá stránky zo šablón v `sablona/` do `docs/` a vypíše, ktoré povinné
údaje ešte chýbajú. Kým niečo chýba, stránky majú značku `noindex` a vyhľadávače
ich nezaradia. Stačí Python 3.9 alebo novší, žiadne ďalšie balíky.

## Štruktúra

| Čo | Kde |
|---|---|
| údaje a texty webu | `udaje.json` |
| šablóny stránok | `sablona/` (`_casti/` = hlavička, päta, ikony) |
| hotový web | `docs/` – HTML vyrába `vyrob.py`, štýly, skript, písma a obrázky sú v `docs/assets/` |
| výroba webu | `vyrob.py` |

HTML v `docs/` sa neupravuje ručne, pri ďalšom `python3 vyrob.py` by sa prepísalo.

## Objednávka

Formulár nič neposiela na server a nič neukladá. Z vyplnených údajov poskladá správu
a otvorí ju vo WhatsAppe, v SMS alebo v e-maile – odoslanie potvrdí zákazník sám.
Poloha auta sa pridá len na jeho kliknutie. Web nepoužíva cookies ani analytiku
a nenačítava nič z cudzích serverov.

## Vlastná doména

1. V `udaje.json` vyplň `"vlastna_domena"` (napr. `mobilnymechanik.sk`) a spusti
   `python3 vyrob.py` – vytvorí `docs/CNAME` a prepíše adresy na doménu.
2. V DNS domény nastav záznamy pre GitHub Pages: `A` na `@` → `185.199.108.153`,
   `185.199.109.153`, `185.199.110.153`, `185.199.111.153` a `CNAME` na `www` →
   `apoliak7777.github.io`.
3. V nastaveniach repa (Pages) zapni *Enforce HTTPS*, keď GitHub vydá certifikát.

## Písma a fotky

Písmo Archivo, SIL Open Font License 1.1 – `docs/assets/pisma/OFL-Archivo.txt` (staršie písma Barlow
s `OFL.txt` ostávajú v priečinku, web ich už nenačítava).

Fotky sú z Unsplash (licencia Unsplash), zdroje sú v `docs/assets/foto/ZDROJ.txt`. Keď budú vlastné
fotky, nahradia sa súbory `docs/assets/foto/<meno>-<šírka>.webp` s rovnakými menami.

## Licencia

Všetky práva vyhradené © Apoliak. Kód, dizajn, texty ani obrázky nie je dovolené kopírovať, upravovať, šíriť ani inak použiť bez predchádzajúceho písomného súhlasu. Repozitár je verejný len kvôli prevádzke webu, nejde o open source. Plné znenie je v súbore [LICENSE](LICENSE).
