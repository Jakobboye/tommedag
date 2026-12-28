"""Client for the services used by Follo Ren's collection calendar."""

from __future__ import annotations

import asyncio
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
import json
import re
from urllib.parse import urlencode, urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout

PAGE_URL = "https://folloren.no/hjemme/nar-blir-avfallet-tomt/"
SITE_PROXY_URL = "https://norkartrenovasjon.azurewebsites.net/proxyserver.ashx"
PROXY_URL = "https://minrenovasjonweb.api.nkprod.no/edge/proxyserver.ashx"
SEARCH_URL = PROXY_URL
CAPABILITIES_URL = (
    "https://www.webatlas.no/wacloud/servicerepository/"
    "CatalogueService.svc/json/GetAppServices?AppId=MobilOS-NorkartRenovasjon"
)
API_URL = "https://komteksky.norkart.no/MinRenovasjon.Api"
TIMEOUT = ClientTimeout(total=30)
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


class FolloRenError(Exception):
    """The service could not be contacted or returned invalid data."""


@dataclass(frozen=True)
class Address:
    """The address identifiers required by the collection service."""

    municipality: str
    road_id: str
    road_name: str
    house: str
    label: str

    @property
    def unique_id(self) -> str:
        return f"{self.municipality}-{self.road_id}-{self.house.casefold()}"

    def as_dict(self) -> dict[str, str]:
        return {
            "municipality": self.municipality,
            "road_id": self.road_id,
            "road_name": self.road_name,
            "house": self.house,
            "label": self.label,
        }


@dataclass(frozen=True)
class Fraction:
    """Collection dates for one fraction."""

    id: int
    name: str
    dates: tuple[date, ...]


@dataclass(frozen=True)
class SiteConfig:
    """The public settings embedded in Follo Ren's page."""

    municipalities: tuple[str, ...]
    app_key: str


def parse_site_config(html: str) -> SiteConfig:
    match = re.search(r"var\s+norkart_renovation\s*=\s*(\{.*?\})\s*;", html)
    if not match:
        raise FolloRenError("Follo Ren's service configuration was not found")
    try:
        value = json.loads(match.group(1))
        municipalities = value["municipalities"]
        key = value["appKey"]
        proxy = value["proxyUrl"]
        capabilities = value["capabilitiesUrl"]
        if (
            not isinstance(municipalities, list)
            or not municipalities
            or not all(
                isinstance(item, str) and re.fullmatch(r"\d{4}", item)
                for item in municipalities
            )
            or not isinstance(key, str)
            or not key
            or proxy not in (SITE_PROXY_URL + "?server=", PROXY_URL + "?server=")
            or capabilities != CAPABILITIES_URL
        ):
            raise ValueError("Unexpected configuration")
    except (KeyError, TypeError, ValueError) as err:
        raise FolloRenError("Invalid Follo Ren service configuration") from err
    return SiteConfig(tuple(municipalities), key)


def parse_addresses(payload: object) -> list[Address]:
    try:
        if not isinstance(payload, dict):
            raise ValueError("Expected an object")
        results = []
        for group in payload.values():
            if not isinstance(group, dict) or not isinstance(group.get("Roads"), list):
                raise ValueError("Invalid address results")
            for road in group["Roads"]:
                for item in road["Addresses"]:
                    municipality = str(road["MunicipalityNo"])
                    road_id = str(road["Id"])
                    road_name = road["RoadName"]
                    house = item["House"]
                    municipality_name = road["MunicipalityName"]
                    if (
                        not re.fullmatch(r"\d{4}", municipality)
                        or not road_id.isdigit()
                        or not all(
                            isinstance(value, str) and value
                            for value in (road_name, house, municipality_name)
                        )
                    ):
                        raise ValueError("Invalid address")
                    results.append(
                        Address(
                            municipality, road_id, road_name, house,
                            f"{road_name} {house}, {municipality_name}",
                        )
                    )
        return results
    except (KeyError, TypeError, ValueError) as err:
        raise FolloRenError("Invalid address search response") from err


def parse_collections(fractions: object, calendar: object) -> dict[int, Fraction]:
    try:
        if not isinstance(fractions, list) or not isinstance(calendar, list):
            raise ValueError("Expected lists")
        names: dict[int, str] = {}
        for item in fractions:
            fraction_id, name = item["Id"], item["Navn"]
            if not isinstance(fraction_id, int) or not isinstance(name, str) or not name:
                raise ValueError("Invalid fraction")
            names[fraction_id] = name
        dates: dict[int, set[date]] = {}
        for item in calendar:
            fraction_id = item["FraksjonId"]
            if not isinstance(fraction_id, int) or fraction_id not in names:
                raise ValueError("Unknown fraction")
            raw_dates = item["Tommedatoer"]
            if isinstance(raw_dates, str):
                raw_dates = raw_dates.split(",") if raw_dates else []
            if not isinstance(raw_dates, list):
                raise ValueError("Invalid dates")
            values = dates.setdefault(fraction_id, set())
            for value in raw_dates:
                if not isinstance(value, str):
                    raise ValueError("Invalid date")
                values.add(datetime.fromisoformat(value.strip()).date())
        return {
            fraction_id: Fraction(fraction_id, names[fraction_id], tuple(sorted(values)))
            for fraction_id, values in dates.items()
        }
    except (KeyError, TypeError, ValueError) as err:
        raise FolloRenError("Invalid collection calendar response") from err


class FolloRenClient:
    """Access the same public services as the Follo Ren website."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session

    async def _get(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        json_response: bool = True,
    ) -> object:
        try:
            request_headers = {**REQUEST_HEADERS, **(headers or {})}
            async with self._session.get(
                url, params=params, headers=request_headers, timeout=TIMEOUT, allow_redirects=False
            ) as response:
                response.raise_for_status()
                if 300 <= response.status < 400:
                    raise FolloRenError("Unexpected redirect from collection service")
                if json_response:
                    return await response.json(content_type=None)
                return await response.text()
        except (ClientError, TimeoutError, ValueError) as err:
            raise FolloRenError("Could not retrieve data from the collection service") from err

    async def _config(self) -> SiteConfig:
        html = await self._get(PAGE_URL, json_response=False)
        if not isinstance(html, str):
            raise FolloRenError("Invalid Follo Ren page")
        return parse_site_config(html)

    async def search(self, term: str) -> list[Address]:
        config = await self._config()

        async def search_municipality(municipality: str) -> list[Address]:
            payload = await self._get(
                SEARCH_URL,
                params={
                    "searchString": term,
                    "municipality": municipality,
                    "weightedMunicipality": municipality,
                    "firstIndex": "0",
                    "maxNoOfResults": "10",
                    "language": "NO",
                    "coordsys": "84",
                    "clientID": f"Android-Renovasjon-{municipality}",
                },
            )
            return parse_addresses(payload)

        groups = await asyncio.gather(
            *(search_municipality(m) for m in config.municipalities)
        )
        addresses = {address.unique_id: address for group in groups for address in group}
        return sorted(addresses.values(), key=lambda address: address.label.casefold())

    async def collections(self, address: Address, today: date) -> dict[int, Fraction]:
        config = await self._config()
        if address.municipality not in config.municipalities:
            raise FolloRenError("Address municipality is no longer supported")
        capabilities = await self._get(PROXY_URL, params={"server": CAPABILITIES_URL})
        if not isinstance(capabilities, list):
            raise FolloRenError("Invalid service discovery response")
        urls = [
            item.get("URL") for item in capabilities
            if isinstance(item, dict) and item.get("Name") == "KomtekSky_REN"
        ]
        if len(urls) != 1 or not isinstance(urls[0], str):
            raise FolloRenError("Collection service was not found")
        url = urlsplit(urls[0])
        if (
            url.scheme != "https"
            or url.netloc != "komteksky.norkart.no"
            or url.path.rstrip("/").lower() != "/minrenovasjon.api"
            or url.query
            or url.fragment
        ):
            raise FolloRenError("Unexpected collection service URL")

        headers = {"RenovasjonAppKey": config.app_key, "Kommunenr": address.municipality}
        # Match the website's six-month horizon without guessing collection dates.
        month = today.month + 6
        year = today.year + (month - 1) // 12
        month = (month - 1) % 12 + 1
        horizon = date(year, month, min(today.day, monthrange(year, month)[1]))
        query = urlencode({
            "kommunenr": address.municipality,
            "gatenavn": address.road_name,
            "gatekode": address.road_id,
            "husnr": address.house,
            "dato": horizon.isoformat(),
        })
        fractions, calendar = await asyncio.gather(
            self._get(PROXY_URL, params={"server": f"{API_URL}/api/fraksjoner/"}, headers=headers),
            self._get(PROXY_URL, params={"server": f"{API_URL}/api/tommekalender/?{query}"}, headers=headers),
        )
        return parse_collections(fractions, calendar)
