"""Draw the generated properties of the data set and write them as YAML.

Run with ``make corpus-properties``. The seed is fixed, so the result is always the same, and a
test checks that the files in the repository match it. Handwritten properties
(``alkupera: kasin``) are never touched.
"""

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Any

import yaml

from guest_rag.corpus.loader import CORPUS_DIR, CorpusError, load_corpus, load_property
from guest_rag.corpus.models import Company, CompanyType, Origin, Property, Rules, Topic

SEED = 20261223
PROPERTIES_PER_COMPANY = 16
MIN_OVERRIDES, MAX_OVERRIDES = 3, 7


@dataclass(frozen=True)
class _Profile:
    """What varies between company types. All places are fictional."""

    names: tuple[str, ...]
    streets: tuple[str, ...]
    town: str
    descriptions: tuple[str, ...]
    bedrooms: tuple[int, ...]
    waste_places: tuple[str, ...]
    key_methods: tuple[str, ...]


_PROFILES = {
    CompanyType.COTTAGES: _Profile(
        names=(
            "Koivula", "Kuusela", "Mäntylä", "Rantala", "Lepola", "Kaislaranta",
            "Lahdenperä", "Saarela", "Niemelä", "Honkaranta", "Metsätähti", "Kallioniemi",
            "Pihlajapiha", "Joutsenlahti", "Kurkiniemi", "Suvikallio", "Tuulentupa", "Lumpeenkukka",
        ),
        streets=("Rantatie", "Mökkitie", "Lahdentie", "Niementie", "Saunapolku", "Kalastajantie"),
        town="Hopeajärvi",
        descriptions=(
            "Hirsimökki aivan veden äärellä.",
            "Rauhallinen mökki metsän reunassa.",
            "Valoisa mökki, jonka terassilta näkee järvelle.",
            "Perinteinen mökki suuren pihan keskellä.",
            "Uudehko mökki loivalla rantatontilla.",
        ),
        bedrooms=(1, 2, 3, 4),
        waste_places=("piha", "jatekatos", "parkkipaikka"),
        key_methods=("koodilukko", "avainboksi"),
    ),
    CompanyType.CITY_APARTMENTS: _Profile(
        names=(
            "Asemakoti", "Torikulma", "Satamakoti", "Kirjastokoti", "Teatterikulma",
            "Jokikoti", "Siltakoti", "Kauppahallin koti", "Mansardi", "Tehtaankulma",
            "Yliopistokoti", "Linnakulma", "Kanavakoti", "Museokulma", "Puutalokoti",
            "Kattohuoneisto", "Kellotapuli", "Vanha Apteekki",
        ),
        streets=("Asemakatu", "Torikatu", "Satamakatu", "Kirjastokatu", "Jokikatu", "Tehtaankatu"),
        town="Uusisatama",
        descriptions=(
            "Kompakti asunto lähellä keskustan palveluita.",
            "Hiljainen asunto sisäpihan puolella.",
            "Remontoitu asunto vanhassa kivitalossa.",
            "Valoisa asunto vilkkaan kadun varrella.",
            "Käytännöllinen asunto hyvien kulkuyhteyksien varrella.",
        ),
        bedrooms=(0, 1, 2),
        waste_places=("piha", "jatekatos", "kellari"),
        key_methods=("koodilukko", "avainboksi"),
    ),
    CompanyType.SKI_RESORT: _Profile(
        names=(
            "Aurinkorinne", "Porokello", "Tunturituuli", "Kiepinrinne", "Hangenhelmi",
            "Lumikko", "Naali", "Riekko", "Tunturikoivu", "Kuukkeli", "Latupirtti", "Kaamos",
            "Pakkasukko", "Jääkide", "Huurre", "Rinnetupa", "Kelopirtti", "Tykkylumi",
        ),
        streets=("Rinnetie", "Hissitie", "Latutie", "Tunturintie", "Porokuja", "Kelokuja"),
        town="Lumotunturi",
        descriptions=(
            "Huoneisto rinteen juurella, hissille pääsee kävellen.",
            "Tunnelmallinen huoneisto latuverkoston varrella.",
            "Tilava huoneisto, jonka ikkunoista näkee tunturille.",
            "Kelohirsinen huoneisto rauhallisen kujan päässä.",
            "Nykyaikainen huoneisto lähellä hiihtokeskuksen palveluita.",
        ),
        bedrooms=(1, 2, 3),
        waste_places=("jatekatos", "parkkipaikka", "kellari"),
        key_methods=("koodilukko", "avainboksi", "vastaanotto"),
    ),
}  # fmt: skip


def _yes(rng: Random, probability: float = 0.5) -> bool:
    return rng.random() < probability


def _clock(hour: int) -> str:
    return f"{hour:02d}:00"


# One function per topic. Each returns the topic as it would be read from YAML, so the models
# check the drawn values exactly like handwritten ones.


def _arrival(rng: Random, _: _Profile) -> dict[str, Any]:
    start = rng.randint(14, 17)
    rule: dict[str, Any] = {"alkaen": _clock(start), "takaraja": _yes(rng)}
    if rule["takaraja"]:
        rule["takaraja_klo"] = _clock(rng.randint(20, 23))
    rule["aikainen_mahdollinen"] = _yes(rng)
    if rule["aikainen_mahdollinen"]:
        rule["aikainen_aikaisintaan"] = _clock(rng.randint(12, start - 1))
        rule["aikainen_maksu_eur"] = rng.choice((0, 10, 15, 20, 25, 30))
    return rule


def _departure(rng: Random, _: _Profile) -> dict[str, Any]:
    latest = rng.randint(10, 12)
    rule: dict[str, Any] = {"viimeistaan": _clock(latest), "myohainen_mahdollinen": _yes(rng)}
    if rule["myohainen_mahdollinen"]:
        rule["myohainen_viimeistaan"] = _clock(rng.randint(latest + 1, 14))
        rule["myohainen_maksu_eur"] = rng.choice((0, 10, 15, 20, 25, 30))
    return rule


def _keys(rng: Random, profile: _Profile) -> dict[str, Any]:
    method = rng.choice(profile.key_methods)
    if method == "koodilukko":
        return {"tapa": method}
    dropoff = rng.choice((method, "keittion_poyta", "postiluukku"))
    return {"tapa": method, "nouto": method, "palautus": dropoff}


def _pets(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng, 0.7):
        return {"sallittu": False}
    fee = rng.choice((0, 5, 10, 12, 15, 20, 25))
    return {"sallittu": True, "maksu_eur_yo": fee, "enintaan": rng.randint(1, 3)}


def _extra_guests(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng, 0.7):
        return {"sallittu": False}
    fee = rng.choice((10, 15, 20, 25, 30))
    return {"sallittu": True, "enintaan": rng.randint(1, 3), "maksu_eur_hlo_yo": fee}


def _children(rng: Random, _: _Profile) -> dict[str, Any]:
    return {"vauvansanky": _yes(rng), "syottotuoli": _yes(rng)}


def _beds(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng):
        return {"erotettavissa": False}
    return {"erotettavissa": True, "pyydettava_etukateen": _yes(rng)}


def _linen(rng: Random, _: _Profile) -> dict[str, Any]:
    rule: dict[str, Any] = {
        "lakanat_sisaltyy": _yes(rng),
        "pyyhkeet_sisaltyy": _yes(rng),
        "hajusteeton_pesu": _yes(rng),
    }
    if not (rule["lakanat_sisaltyy"] and rule["pyyhkeet_sisaltyy"]):
        rule["maksu_eur_hlo"] = rng.choice((8, 10, 12, 15, 18, 20))
    return rule


def _cleaning(rng: Random, _: _Profile) -> dict[str, Any]:
    method = rng.choice(("sisaltyy", "itse_tai_maksu", "itse"))
    rule: dict[str, Any] = {"tapa": method}
    if method == "itse_tai_maksu":
        rule["maksu_eur"] = rng.randrange(50, 130, 10)
    if method == "sisaltyy":
        rule["lahtotehtavat"] = rng.choice((["astiat"], ["roskat"], ["astiat", "roskat"]))
    else:
        rule["lahtotehtavat"] = ["astiat", "roskat", *rng.choice(([], ["lakanat"])), "imurointi"]
    return rule


def _waste(rng: Random, profile: _Profile) -> dict[str, Any]:
    return {"paikka": rng.choice(profile.waste_places)}


def _parking(rng: Random, _: _Profile) -> dict[str, Any]:
    spaces = rng.randint(0, 3)
    if spaces == 0:
        return {"paikkoja": 0}
    return {
        "paikkoja": spaces,
        "varattava_etukateen": _yes(rng),
        "maksu_eur_vrk": rng.choice((0, 5, 8, 10, 15)),
        "sahkoauton_lataus": _yes(rng),
    }


def _sauna(rng: Random, _: _Profile) -> dict[str, Any]:
    kind = rng.choice(("oma", "yhteinen", "ei"))
    if kind == "ei":
        return {"tyyppi": kind}
    return {"tyyppi": kind, "maksu_eur_kerta": 0 if kind == "oma" else rng.choice((0, 5, 10, 15))}


def _quiet_hours(rng: Random, _: _Profile) -> dict[str, Any]:
    return {"alkaa": _clock(rng.randint(21, 23)), "paattyy": _clock(rng.randint(6, 8))}


def _cancellation(rng: Random, _: _Profile) -> dict[str, Any]:
    return {
        "maksuton_viimeistaan_vrk": rng.choice((3, 7, 14, 21, 30)),
        "myohainen_veloitus_prosentti": rng.choice((30, 50, 80, 100)),
    }


def _internet(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng, 0.8):
        return {"saatavilla": False}
    return {
        "saatavilla": True,
        "nopeus_mbit": rng.choice((10, 25, 50, 100, 200, 300)),
        "maksu_eur_vrk": rng.choice((0, 0, 0, 3, 5)),  # usually free
        "salasana_loytyy": rng.choice(("viesti", "opaskansio", "reitittimen_tarra")),
    }


def _television(rng: Random, _: _Profile) -> dict[str, Any]:
    return {"tyyppi": rng.choice(("alytelevisio", "tavallinen", "ei"))}


def _equipment(rng: Random, _: _Profile) -> dict[str, Any]:
    return {"silitysrauta": _yes(rng), "hiustenkuivaaja": _yes(rng)}


def _firewood(rng: Random, _: _Profile) -> dict[str, Any]:
    if _yes(rng):
        return {"sisaltyy": True}
    return {"sisaltyy": False, "maksu_eur_sakki": rng.choice((6, 8, 10, 12))}


def _boat(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng, 0.7):
        return {"kaytettavissa": False}
    return {"kaytettavissa": True, "maksu_eur_vrk": rng.choice((0, 10, 15, 20, 25))}


def _ski_storage(rng: Random, _: _Profile) -> dict[str, Any]:
    if not _yes(rng, 0.7):
        return {"saatavilla": False}
    return {"saatavilla": True, "maksu_eur_vrk": rng.choice((0, 3, 5, 8))}


_DRAW: dict[Topic, Callable[[Random, _Profile], dict[str, Any]]] = {
    Topic.ARRIVAL: _arrival,
    Topic.DEPARTURE: _departure,
    Topic.KEYS: _keys,
    Topic.PETS: _pets,
    Topic.EXTRA_GUESTS: _extra_guests,
    Topic.CHILDREN: _children,
    Topic.BEDS: _beds,
    Topic.LINEN: _linen,
    Topic.CLEANING: _cleaning,
    Topic.WASTE: _waste,
    Topic.PARKING: _parking,
    Topic.SAUNA: _sauna,
    Topic.QUIET_HOURS: _quiet_hours,
    Topic.CANCELLATION: _cancellation,
    Topic.INTERNET: _internet,
    Topic.TELEVISION: _television,
    Topic.EQUIPMENT: _equipment,
    Topic.FIREWOOD: _firewood,
    Topic.BOAT: _boat,
    Topic.SKI_STORAGE: _ski_storage,
}


def _draw_overrides(rng: Random, company: Company, profile: _Profile) -> Rules:
    """Draw exceptions to some of the company's rules.

    Only topics the company has are used: they suit the company type, and a topic missing from
    the company stays missing everywhere, which gives questions without an answer.
    """
    common = dict(company.rules.items())
    count = rng.randint(MIN_OVERRIDES, MAX_OVERRIDES)
    overrides: dict[str, Any] = {}
    for topic in rng.sample(list(common), count):
        while True:  # draw again until the exception really differs from the common rule
            rule = _DRAW[topic](rng, profile)
            if Rules.model_validate({topic: rule}).items() != [(topic, common[topic])]:
                break
        overrides[topic] = rule
    return Rules.model_validate(overrides)


def _slugify(name: str) -> str:
    return name.lower().translate(str.maketrans("äö ", "ao-"))


def generate_properties(
    company: Company, seed: int, count: int, taken_names: set[str]
) -> list[Property]:
    """Draw ``count`` properties whose names are not in ``taken_names``.

    Every company has its own random sequence, so changing one does not change the others.
    Raises CorpusError if there are not enough names.
    """
    profile = _PROFILES[company.type]
    taken = {name.casefold() for name in taken_names}
    names = [name for name in profile.names if name.casefold() not in taken]
    if count > len(names):
        raise CorpusError(f"{company.slug}: {count} properties need more than {len(names)} names")

    rng = Random(f"{seed}:{company.slug}")
    house_numbers = rng.sample(range(1, 61), count)  # all different, so addresses are too
    drawn = []
    for name, house_number in zip(rng.sample(names, count), house_numbers, strict=True):
        bedrooms = rng.choice(profile.bedrooms)
        data = {
            "slug": _slugify(name),
            "nimi": name,
            "alkupera": Origin.GENERATED,
            "osoite": f"{rng.choice(profile.streets)} {house_number}, {profile.town}",
            "vieraita_enintaan": 2 * max(bedrooms, 1) + rng.randint(0, 2),
            "makuuhuoneita": bedrooms,
            "kuvaus": rng.choice(profile.descriptions),
            "saannot": _draw_overrides(rng, company, profile),
        }
        drawn.append(Property.model_validate(data))
    return drawn


class _QuotedTimeDumper(yaml.SafeDumper):
    """Writes every clock time in quotes, as the loader asks people to do.

    PyYAML itself would quote 22:00 but not 07:00.
    """


def _represent_text(dumper: yaml.SafeDumper, text: str) -> yaml.ScalarNode:
    style = '"' if re.fullmatch(r"\d\d:\d\d", text) else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_QuotedTimeDumper.add_representer(str, _represent_text)


def write_properties(directory: Path, properties: list[Property]) -> None:
    """Replace the generated properties of the company in ``directory`` with ``properties``.

    Raises CorpusError, before changing anything, if a handwritten property has the same slug.
    """
    target = directory / "kohteet"
    target.mkdir(exist_ok=True)
    existing = {path: load_property(path) for path in sorted(target.glob("*.yaml"))}
    new = {target / f"{prop.slug}.yaml": prop for prop in properties}
    for path in new:
        if path in existing and existing[path].origin is Origin.HANDWRITTEN:
            raise CorpusError(f"{path}: refusing to overwrite a handwritten property")

    for path, prop in existing.items():
        if prop.origin is Origin.GENERATED and path not in new:
            path.unlink()
    for path, prop in new.items():
        data = prop.model_dump(mode="json", by_alias=True, exclude_none=True, exclude={"slug"})
        text = yaml.dump(
            data, Dumper=_QuotedTimeDumper, allow_unicode=True, sort_keys=False, width=100
        )
        path.write_text(text, encoding="utf-8")


def main() -> int:
    """Regenerate the generated properties of every company. Return the exit status."""
    try:
        for corpus in load_corpus(CORPUS_DIR):
            handwritten = {p.name for p in corpus.properties if p.origin is Origin.HANDWRITTEN}
            drawn = generate_properties(corpus.company, SEED, PROPERTIES_PER_COMPANY, handwritten)
            write_properties(corpus.directory, drawn)
            print(f"{corpus.company.slug}: {len(drawn)} properties written")
    except CorpusError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
