"""Schema of the YAML data set.

The YAML keys are Finnish (the data set is in Finnish), the Python names English; ``alias``
connects the two. The models are strict: an unknown key, a wrong type or a contradiction such
as "pets forbidden, fee 15 euros" is an error, so a mistake cannot end up in the data set.

A rule field that only makes sense in some cases (the pet fee when pets are allowed) is
required in those cases and rejected in others. A missing value is therefore never ambiguous:
a free service has the price 0.
"""

import re
from datetime import time
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    model_validator,
)

_CLOCK_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _parse_clock_time(value: object) -> time:
    """Accept only text such as "22:00".

    YAML 1.1 reads an unquoted 22:00 as the base-60 number 1320, so a number here almost
    always means that the quotes are missing.
    """
    if isinstance(value, int):
        raise ValueError('quote the time in YAML, for example "22:00"')
    if not isinstance(value, str) or _CLOCK_TIME.fullmatch(value) is None:
        raise ValueError('expected a time as HH:MM, for example "07:00"')
    return time.fromisoformat(value)


ClockTime = Annotated[
    time,
    BeforeValidator(_parse_clock_time),
    # Written back in the same form as it is read; the default would be "22:00:00".
    PlainSerializer(lambda value: value.strftime("%H:%M"), return_type=str, when_used="json"),
]
Price = Annotated[int, Field(ge=0, le=999)]  # whole euros
SmallCount = Annotated[int, Field(ge=1, le=9)]
Text = Annotated[str, Field(min_length=1)]


class CorpusModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    def _require_only_if(self, condition: bool, *fields: str) -> None:
        """Require the fields if ``condition`` holds, reject them otherwise."""
        model_fields = type(self).model_fields
        wrong = [
            str(model_fields[name].alias)
            for name in fields
            if (getattr(self, name) is not None) != condition
        ]
        if wrong:
            problem = "missing" if condition else "not allowed with the other values"
            raise ValueError(f"{problem}: {', '.join(wrong)}")


class TopicRule(CorpusModel):
    """What a company or a property says about one topic."""


# Enum fields are not strict: strict mode would accept only enum members, but YAML has text.


class KeyMethod(StrEnum):
    CODE_LOCK = "koodilukko"
    KEY_BOX = "avainboksi"
    RECEPTION = "vastaanotto"


class KeyPlace(StrEnum):
    KEY_BOX = "avainboksi"
    RECEPTION = "vastaanotto"
    KITCHEN_TABLE = "keittion_poyta"
    MAIL_SLOT = "postiluukku"


class CleaningMethod(StrEnum):
    INCLUDED = "sisaltyy"
    SELF_OR_FEE = "itse_tai_maksu"
    SELF = "itse"


class DepartureTask(StrEnum):
    DISHES = "astiat"
    TRASH = "roskat"
    SHEETS = "lakanat"
    VACUUMING = "imurointi"


class WastePlace(StrEnum):
    YARD = "piha"
    SHELTER = "jatekatos"
    PARKING_AREA = "parkkipaikka"
    BASEMENT = "kellari"


class SaunaType(StrEnum):
    PRIVATE = "oma"
    SHARED = "yhteinen"
    NONE = "ei"


class PasswordPlace(StrEnum):
    MESSAGE = "viesti"  # sent to the guest before arrival
    GUEST_FOLDER = "opaskansio"
    ROUTER_LABEL = "reitittimen_tarra"


class TelevisionType(StrEnum):
    SMART = "alytelevisio"
    BASIC = "tavallinen"
    NONE = "ei"


class ArrivalRule(TopicRule):
    start: ClockTime = Field(alias="alkaen")
    has_deadline: bool = Field(alias="takaraja")
    deadline: ClockTime | None = Field(default=None, alias="takaraja_klo")
    early_possible: bool = Field(alias="aikainen_mahdollinen")
    early_from: ClockTime | None = Field(default=None, alias="aikainen_aikaisintaan")
    early_fee_eur: Price | None = Field(default=None, alias="aikainen_maksu_eur")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.has_deadline, "deadline")
        self._require_only_if(self.early_possible, "early_from", "early_fee_eur")
        if self.early_from is not None and self.early_from >= self.start:
            raise ValueError("aikainen_aikaisintaan must be before alkaen")
        if self.deadline is not None and self.start >= self.deadline:
            raise ValueError("alkaen must be before takaraja_klo")
        return self


class DepartureRule(TopicRule):
    latest: ClockTime = Field(alias="viimeistaan")
    late_possible: bool = Field(alias="myohainen_mahdollinen")
    late_until: ClockTime | None = Field(default=None, alias="myohainen_viimeistaan")
    late_fee_eur: Price | None = Field(default=None, alias="myohainen_maksu_eur")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.late_possible, "late_until", "late_fee_eur")
        if self.late_until is not None and self.latest >= self.late_until:
            raise ValueError("viimeistaan must be before myohainen_viimeistaan")
        return self


class KeysRule(TopicRule):
    """How guests get in. Codes themselves are secrets and never part of the data set."""

    method: KeyMethod = Field(alias="tapa", strict=False)
    pickup: KeyPlace | None = Field(default=None, alias="nouto", strict=False)
    dropoff: KeyPlace | None = Field(default=None, alias="palautus", strict=False)

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.method is not KeyMethod.CODE_LOCK, "pickup", "dropoff")
        return self


class PetsRule(TopicRule):
    allowed: bool = Field(alias="sallittu")
    fee_eur_per_night: Price | None = Field(default=None, alias="maksu_eur_yo")
    max_count: SmallCount | None = Field(default=None, alias="enintaan")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.allowed, "fee_eur_per_night", "max_count")
        return self


class ExtraGuestsRule(TopicRule):
    """Guests beyond the property's normal maximum."""

    allowed: bool = Field(alias="sallittu")
    max_count: SmallCount | None = Field(default=None, alias="enintaan")
    fee_eur_per_person_night: Price | None = Field(default=None, alias="maksu_eur_hlo_yo")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.allowed, "max_count", "fee_eur_per_person_night")
        return self


class ChildrenRule(TopicRule):
    cot: bool = Field(alias="vauvansanky")
    high_chair: bool = Field(alias="syottotuoli")


class BedsRule(TopicRule):
    separable: bool = Field(alias="erotettavissa")
    request_in_advance: bool | None = Field(default=None, alias="pyydettava_etukateen")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.separable, "request_in_advance")
        return self


class LinenRule(TopicRule):
    """The fee is for the items that are not included."""

    sheets_included: bool = Field(alias="lakanat_sisaltyy")
    towels_included: bool = Field(alias="pyyhkeet_sisaltyy")
    fragrance_free: bool = Field(alias="hajusteeton_pesu")
    fee_eur_per_person: Price | None = Field(default=None, alias="maksu_eur_hlo")

    @model_validator(mode="after")
    def _check(self) -> Self:
        all_included = self.sheets_included and self.towels_included
        self._require_only_if(not all_included, "fee_eur_per_person")
        return self


class CleaningRule(TopicRule):
    method: CleaningMethod = Field(alias="tapa", strict=False)
    fee_eur: Price | None = Field(default=None, alias="maksu_eur")
    departure_tasks: list[Annotated[DepartureTask, Field(strict=False)]] = Field(
        alias="lahtotehtavat"
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.method is CleaningMethod.SELF_OR_FEE, "fee_eur")
        return self


class WasteRule(TopicRule):
    place: WastePlace = Field(alias="paikka", strict=False)


class ParkingRule(TopicRule):
    spaces: Annotated[int, Field(ge=0, le=9)] = Field(alias="paikkoja")
    book_in_advance: bool | None = Field(default=None, alias="varattava_etukateen")
    fee_eur_per_day: Price | None = Field(default=None, alias="maksu_eur_vrk")
    ev_charging: bool | None = Field(default=None, alias="sahkoauton_lataus")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.spaces > 0, "book_in_advance", "fee_eur_per_day", "ev_charging")
        return self


class SaunaRule(TopicRule):
    type: SaunaType = Field(alias="tyyppi", strict=False)
    fee_eur_per_use: Price | None = Field(default=None, alias="maksu_eur_kerta")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.type is not SaunaType.NONE, "fee_eur_per_use")
        return self


class QuietHoursRule(TopicRule):
    start: ClockTime = Field(alias="alkaa")
    end: ClockTime = Field(alias="paattyy")


class CancellationRule(TopicRule):
    free_until_days: Annotated[int, Field(ge=1, le=90)] = Field(alias="maksuton_viimeistaan_vrk")
    late_charge_percent: Annotated[int, Field(ge=1, le=100)] = Field(
        alias="myohainen_veloitus_prosentti"
    )


class InternetRule(TopicRule):
    """The Wi-Fi password is a secret: the data set only says where the guest finds it."""

    available: bool = Field(alias="saatavilla")
    speed_mbit: Annotated[int, Field(ge=1, le=999)] | None = Field(
        default=None, alias="nopeus_mbit"
    )
    fee_eur_per_day: Price | None = Field(default=None, alias="maksu_eur_vrk")
    password_place: PasswordPlace | None = Field(
        default=None, alias="salasana_loytyy", strict=False
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.available, "speed_mbit", "fee_eur_per_day", "password_place")
        return self


class TelevisionRule(TopicRule):
    type: TelevisionType = Field(alias="tyyppi", strict=False)


class EquipmentRule(TopicRule):
    iron: bool = Field(alias="silitysrauta")
    hair_dryer: bool = Field(alias="hiustenkuivaaja")


class FirewoodRule(TopicRule):
    included: bool = Field(alias="sisaltyy")
    fee_eur_per_sack: Price | None = Field(default=None, alias="maksu_eur_sakki")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(not self.included, "fee_eur_per_sack")
        return self


class BoatRule(TopicRule):
    available: bool = Field(alias="kaytettavissa")
    fee_eur_per_day: Price | None = Field(default=None, alias="maksu_eur_vrk")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.available, "fee_eur_per_day")
        return self


class SkiStorageRule(TopicRule):
    available: bool = Field(alias="saatavilla")
    fee_eur_per_day: Price | None = Field(default=None, alias="maksu_eur_vrk")

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._require_only_if(self.available, "fee_eur_per_day")
        return self


class Topic(StrEnum):
    """Everything a rule can be about. The values are the keys of ``saannot`` in YAML."""

    ARRIVAL = "saapuminen"
    DEPARTURE = "lahto"
    KEYS = "avaimet"
    PETS = "lemmikit"
    EXTRA_GUESTS = "lisavieraat"
    CHILDREN = "lapset"
    BEDS = "vuoteet"
    LINEN = "liinavaatteet"
    CLEANING = "loppusiivous"
    WASTE = "jatteet"
    PARKING = "pysakointi"
    SAUNA = "sauna"
    QUIET_HOURS = "hiljaisuus"
    CANCELLATION = "peruutus"
    INTERNET = "internet"
    TELEVISION = "televisio"
    EQUIPMENT = "varusteet"
    FIREWOOD = "polttopuut"
    BOAT = "vene"
    SKI_STORAGE = "suksisailytys"


class Rules(CorpusModel):
    """The rules of a company, or a property's exceptions to them. Topics may be left out."""

    arrival: ArrivalRule | None = Field(default=None, alias="saapuminen")
    departure: DepartureRule | None = Field(default=None, alias="lahto")
    keys: KeysRule | None = Field(default=None, alias="avaimet")
    pets: PetsRule | None = Field(default=None, alias="lemmikit")
    extra_guests: ExtraGuestsRule | None = Field(default=None, alias="lisavieraat")
    children: ChildrenRule | None = Field(default=None, alias="lapset")
    beds: BedsRule | None = Field(default=None, alias="vuoteet")
    linen: LinenRule | None = Field(default=None, alias="liinavaatteet")
    cleaning: CleaningRule | None = Field(default=None, alias="loppusiivous")
    waste: WasteRule | None = Field(default=None, alias="jatteet")
    parking: ParkingRule | None = Field(default=None, alias="pysakointi")
    sauna: SaunaRule | None = Field(default=None, alias="sauna")
    quiet_hours: QuietHoursRule | None = Field(default=None, alias="hiljaisuus")
    cancellation: CancellationRule | None = Field(default=None, alias="peruutus")
    internet: InternetRule | None = Field(default=None, alias="internet")
    television: TelevisionRule | None = Field(default=None, alias="televisio")
    equipment: EquipmentRule | None = Field(default=None, alias="varusteet")
    firewood: FirewoodRule | None = Field(default=None, alias="polttopuut")
    boat: BoatRule | None = Field(default=None, alias="vene")
    ski_storage: SkiStorageRule | None = Field(default=None, alias="suksisailytys")

    @model_validator(mode="before")
    @classmethod
    def _reject_empty_topics(cls, data: Any) -> Any:
        """A key with nothing after it is None in YAML; do not treat it as left out."""
        if isinstance(data, dict):
            empty = [str(key) for key, value in data.items() if value is None]
            if empty:
                raise ValueError(f"empty topic: {', '.join(empty)}")
        return data

    def items(self) -> list[tuple[Topic, TopicRule]]:
        """The topics that are set, in the order of ``Topic``."""
        rules = [(topic, getattr(self, topic.name.lower())) for topic in Topic]
        return [(topic, rule) for topic, rule in rules if rule is not None]


class CompanyType(StrEnum):
    COTTAGES = "mokit"
    CITY_APARTMENTS = "kaupunkiasunnot"
    SKI_RESORT = "hiihtokeskus"


class Origin(StrEnum):
    HANDWRITTEN = "kasin"
    GENERATED = "generoitu"


class Contact(CorpusModel):
    """Clearly fictional contact details, so they cannot belong to a real person."""

    phone: str = Field(alias="puhelin", pattern=r"^000 \d{3} \d{4}$")
    email: str = Field(alias="sahkoposti", pattern=r"^[a-z.]+@[a-z-]+\.example$")


class Company(CorpusModel):
    slug: Text
    name: Text = Field(alias="nimi")
    type: CompanyType = Field(alias="tyyppi", strict=False)
    description: Text = Field(alias="kuvaus")
    style: Text = Field(alias="tyyli")  # writing style of the generated texts
    contact: Contact = Field(alias="yhteystiedot")
    rules: Rules = Field(alias="saannot")


class Property(CorpusModel):
    slug: Text
    name: Text = Field(alias="nimi")
    origin: Origin = Field(alias="alkupera", strict=False)
    address: Text = Field(alias="osoite")
    max_guests: Annotated[int, Field(ge=1, le=20)] = Field(alias="vieraita_enintaan")
    bedrooms: Annotated[int, Field(ge=0, le=9)] = Field(alias="makuuhuoneita")
    description: Text = Field(alias="kuvaus")
    rules: Rules = Field(alias="saannot")
