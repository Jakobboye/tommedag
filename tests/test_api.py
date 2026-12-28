"""Tests for parsing and requests to the collection service."""

import asyncio
from datetime import date
import json
from urllib.parse import parse_qs, urlsplit

import pytest


def page(api):
    settings = {
        "municipalities": ["3218", "3212"],
        "appKey": "test-key",
        "proxyUrl": api.SITE_PROXY_URL + "?server=",
        "capabilitiesUrl": api.CAPABILITIES_URL,
    }
    return "var norkart_renovation = " + json.dumps(settings) + ";"


def address_response(name="Kveldroveien", house="4"):
    return {
        "AddressSearchResult": {
            "Roads": [{
                "Id": "321803037",
                "RoadName": name,
                "MunicipalityName": "Ås",
                "MunicipalityNo": "3218",
                "Addresses": [{"House": house}],
            }]
        }
    }


def test_config_and_address_parsing(api):
    config = api.parse_site_config(page(api))
    assert config.municipalities == ("3218", "3212")
    assert api.parse_site_config(
        page(api).replace(api.SITE_PROXY_URL, api.PROXY_URL)
    ) == config
    address = api.parse_addresses(address_response())[0]
    assert address.label == "Kveldroveien 4, Ås"
    assert address.unique_id == "3218-321803037-4"
    assert api.parse_addresses({"AddressSearchResult": {"Roads": []}}) == []


def test_untrusted_or_changed_configuration_is_rejected(api):
    with pytest.raises(api.FolloRenError):
        api.parse_site_config(page(api).replace(api.SITE_PROXY_URL, "https://example.com"))
    with pytest.raises(api.FolloRenError):
        api.parse_site_config("missing config")
    with pytest.raises(api.FolloRenError):
        api.parse_addresses({"AddressSearchResult": {"Roads": None}})


def test_dates_are_deduplicated_sorted_and_named(api):
    fractions = [{"Id": 1, "Navn": "Papir"}, {"Id": 2, "Navn": "Matavfall"}]
    calendar = [
        {"FraksjonId": 1, "Tommedatoer": ["2027-01-02T00:00:00", "2026-12-30T00:00:00"]},
        {"FraksjonId": 1, "Tommedatoer": "2027-01-02T00:00:00,2027-02-01T00:00:00"},
        {"FraksjonId": 2, "Tommedatoer": []},
    ]
    result = api.parse_collections(fractions, calendar)
    assert result[1].name == "Papir"
    assert result[1].dates == (date(2026, 12, 30), date(2027, 1, 2), date(2027, 2, 1))
    assert result[2].dates == ()


@pytest.mark.parametrize("calendar", [
    [{"FraksjonId": 3, "Tommedatoer": []}],
    [{"FraksjonId": 1, "Tommedatoer": ["not a date"]}],
    [{"FraksjonId": 1, "Tommedatoer": None}],
    {"not": "a list"},
])
def test_invalid_collection_data_is_not_treated_as_empty(api, calendar):
    with pytest.raises(api.FolloRenError):
        api.parse_collections([{"Id": 1, "Navn": "Papir"}], calendar)


def test_empty_calendar_is_valid(api):
    assert api.parse_collections([], []) == {}


def test_client_search_and_calendar_requests(api):
    class Client(api.FolloRenClient):
        def __init__(self):
            super().__init__(None)
            self.requests = []

        async def _get(self, url, *, params=None, headers=None, json_response=True):
            self.requests.append((url, params, headers))
            if url == api.PAGE_URL:
                return page(api)
            if url == api.SEARCH_URL and params and "searchString" in params:
                return address_response()
            server = params["server"]
            if server == api.CAPABILITIES_URL:
                return [{"Name": "KomtekSky_REN", "URL": api.API_URL}]
            if server.endswith("/api/fraksjoner/"):
                return [{"Id": 1, "Navn": "Papir"}]
            assert parse_qs(urlsplit(server).query)["dato"] == ["2027-02-28"]
            return [{"FraksjonId": 1, "Tommedatoer": ["2026-09-10T00:00:00"]}]

    async def run():
        client = Client()
        addresses = await client.search("Kveldroveien 4")
        assert len(addresses) == 1
        data = await client.collections(addresses[0], date(2026, 8, 31))
        assert data[1].dates == (date(2026, 9, 10),)
        proxy_requests = [item for item in client.requests if item[0] != api.PAGE_URL]
        assert all(
            item[0] == "https://minrenovasjonweb.api.nkprod.no/edge/proxyserver.ashx"
            for item in proxy_requests
        )
        requests = [item for item in client.requests if item[2]]
        assert len(requests) == 2
        assert all(item[2]["Kommunenr"] == "3218" for item in requests)

    asyncio.run(run())


def test_unexpected_discovery_host_is_rejected(api):
    class Client(api.FolloRenClient):
        async def _get(self, url, **kwargs):
            if url == api.PAGE_URL:
                return page(api)
            return [{"Name": "KomtekSky_REN", "URL": "https://attacker.example/MinRenovasjon.Api"}]

    address = api.Address("3218", "1", "Street", "1", "Street 1")
    with pytest.raises(api.FolloRenError, match="Unexpected collection service URL"):
        asyncio.run(Client(None).collections(address, date(2026, 12, 13)))


def test_http_requests_include_safe_headers_and_preserve_api_headers(api):
    class Response:
        status = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def text(self):
            return "ok"

    class Session:
        def __init__(self):
            self.request = None

        def get(self, *args, **kwargs):
            self.request = (args, kwargs)
            return Response()

    session = Session()
    assert asyncio.run(api.FolloRenClient(session)._get(api.PAGE_URL, headers={"Kommunenr": "3218"}, json_response=False)) == "ok"
    headers = session.request[1]["headers"]
    assert headers["User-Agent"] == "Mozilla/5.0"
    assert headers["Accept"]
    assert headers["Kommunenr"] == "3218"


def test_http_errors_and_redirects_are_reported(api):
    class Response:
        status = 302

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

    class Session:
        def get(self, *args, **kwargs):
            return Response()

    with pytest.raises(api.FolloRenError, match="Unexpected redirect"):
        asyncio.run(api.FolloRenClient(Session())._get(api.PAGE_URL))
