# SPDX-FileCopyrightText: 2024 Jonah Brüchert <jbb@kaidan.im>
#
# SPDX-License-Identifier: AGPL-3.0-or-later

#
# Functions in here can be called from region json files in order to
# add some dynamic information to the metadata, such as short-lived tokens.
#

from metadata import HttpSource
from datetime import datetime

import requests


def mvo_keycloak_token(source: HttpSource) -> HttpSource:
    token = requests.post(
        "https://user.mobilitaetsverbuende.at/auth/realms/dbp-public/protocol/openid-connect/token",
        data={
            "client_id": "dbp-public-ui",
            "username": "5f7xgv6ilp@ro5wy.anonbox.net",
            "password": ")#E8qE'~CqND5b#",
            "grant_type": "password",
            "scope": "openid",
        },
    ).json()["access_token"]

    source.options.headers["Authorization"] = f"Bearer {token}"

    return source


def data_public_lu_latest_resource(source: HttpSource) -> HttpSource:
    api = requests.get(source.url).json()
    res = sorted(
        api["resources"],
        key=lambda res: datetime.fromisoformat(res["last_modified"]),
        reverse=True,
    )
    source.url = res[0]["latest"]
    return source


def delhi_gov_in_csrf(source: HttpSource) -> HttpSource:
    from bs4 import BeautifulSoup

    html = requests.get(source.url).text
    element = BeautifulSoup(html, "lxml").find(attrs={"name": "csrfmiddlewaretoken"})
    csrftoken = element["value"]
    source.options.headers["Cookie"] = f"csrftoken={csrftoken}"
    source.options.request_body = f"csrfmiddlewaretoken={csrftoken}"
    return source


def data_kaposvar_latest_resource(source: HttpSource) -> HttpSource:
    import re
    from bs4 import BeautifulSoup
    from urllib.parse import quote, urlsplit

    split_source_url = urlsplit(source.url)

    page_html = requests.get(source.url).text
    page_html_parsed = BeautifulSoup(page_html, "lxml")

    contains_word_gtfs = re.compile(r".*GTFS.*", re.IGNORECASE)
    url_path_tag = page_html_parsed.find("a", string=contains_word_gtfs)
    assert url_path_tag

    url_path = url_path_tag["href"]
    url_path_safe = quote(url_path)

    source.url = f"{split_source_url.scheme}://{split_source_url.netloc}{url_path_safe}"
    return source


def data_hodmezovasarhely_latest_resource(source: HttpSource) -> HttpSource:
    import re
    from bs4 import BeautifulSoup

    page_html = requests.get(source.url).text
    page_html_parsed = BeautifulSoup(page_html, "lxml")

    contains_word_gtfs = re.compile(r".*GTFS.*", re.IGNORECASE)
    url_paragraph_label = page_html_parsed.find("span", string=contains_word_gtfs)
    assert url_paragraph_label

    url_paragraph = url_paragraph_label.parent.parent
    source.url = url_paragraph["href"]
    return source


def data_metroporto_latest_resource(source: HttpSource) -> HttpSource:
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin
    import requests

    headers = {
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/138.0.0.0 Safari/537.36"
        )
    }

    html = requests.get(source.url, headers=headers, timeout=30).text
    soup = BeautifulSoup(html, "html.parser")

    li = soup.select_one("li.last.zip")
    if li is None:
        raise ValueError("Could not find the latest GTFS link on Metro do Porto page")

    a_tag = li.find("a", href=True)
    if a_tag is None:
        raise ValueError("No <a> tag with href found")

    gtfs_url = urljoin(source.url, a_tag["href"])
    source.url = gtfs_url
    return source


def data_stcp_latest_resource(source: HttpSource) -> HttpSource:
    """
    Pick the newest STCP GTFS resource from the Porto open data portal (CKAN).
    source.url is the dataset page, e.g. https://dadosabertos.cm-porto.pt/dataset/<name>
    """
    import re
    from urllib.parse import urlsplit

    parts = urlsplit(source.url)
    dataset = parts.path.rstrip("/").split("/")[-1]
    api = f"{parts.scheme}://{parts.netloc}/api/3/action/package_show"

    response = requests.get(api, params={"id": dataset}, timeout=30)
    response.raise_for_status()
    resources = response.json()["result"]["resources"]
    if not resources:
        raise ValueError("No resources found on STCP page")

    for resource in resources:
        if "mais recente" in resource.get("name", "").lower():
            source.url = resource["url"]
            return source

    date_pattern = re.compile(r"(\d{2}-\d{2}-\d{4})")
    dated = []
    for resource in resources:
        match = date_pattern.search(resource.get("name", ""))
        if match:
            try:
                dated.append((datetime.strptime(match.group(1), "%d-%m-%Y"), resource))
            except ValueError:
                pass

    if not dated:
        raise ValueError("No dated GTFS resources found")

    source.url = max(dated, key=lambda x: x[0])[1]["url"]
    return source


def chile_dtp_downloader(source: HttpSource) -> HttpSource:
    import re
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin

    """
    Fetches the current GTFS feed link from the DTPM Chile website.

    Steps:
    1. Downloads the GTFS vigente page.
    2. Looks for links that match the pattern: GTFS_YYYYMMDD*.zip
       - If found, picks the feed with the most recent date.
    3. If no date-based links are found, falls back to collecting all
       GTFS .zip links and returns the lexicographically largest one.
    4. Returns None if no GTFS links are found at all.
    """
    response = requests.get(source.url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    pattern = re.compile(r"GTFS_(\d{8})[^/]*\.zip")

    dated_feeds = []
    all_gtfs_feeds = []

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "gtfs" in href.lower() and href.lower().endswith(".zip"):
            full_url = urljoin(source.url, href)
            all_gtfs_feeds.append(full_url)

            match = pattern.search(href)
            if match:
                date_str = match.group(1)
                dated_feeds.append((int(date_str), full_url))

    # Case 1: Found valid date-based feeds → choose latest
    if dated_feeds:
        dated_feeds.sort(key=lambda x: x[0], reverse=True)
        source.url = dated_feeds[0][1]
        return source

    # Case 2: Fallback → lexicographically largest GTFS link
    if not all_gtfs_feeds:
        raise ValueError("No GTFS files found!")

    source.url = max(all_gtfs_feeds)
    return source


def data_gov_gr_latest_resource(source: HttpSource) -> HttpSource:
    resources = requests.get(source.url).json()["result"]["resources"]

    gtfs_resources = [
        r for r in resources
        if (r.get("last_modified") or r.get("created"))
        and not r.get("downloadall_datapackage_hash")
    ]

    source.url = max(
        gtfs_resources,
        key=lambda r: datetime.fromisoformat(r["last_modified"] or r["created"])
    )["url"]

    return source


def podgorica_me(source: HttpSource) -> HttpSource:
    from bs4 import BeautifulSoup
    source.url = BeautifulSoup(requests.get("https://podgorica.me/otvoreni-podaci/").text, "html.parser").select_one('a[href$=".zip"]')["href"]
    return source


def data_regione_liguria_latest_resource(source: HttpSource) -> HttpSource:
    resources = requests.get(source.url).json()["result"]["resources"]

    gtfs_resources = [
        r for r in resources
        if r.get("created")
        and r.get("format") == "CSV"
        and "PF" in r["name"]
    ]

    source.url = max(
        gtfs_resources,
        key=lambda r: datetime.fromisoformat(r["created"])
    )["url"]

    return source


def zsk_latest_resource(source: HttpSource) -> HttpSource:
    from bs4 import BeautifulSoup

    resp = requests.post(
        "https://data.slovensko.sk/datasets/search",
        json={
            "language": "sk",
            "page": 1,
            "pageSize": 1,
            "filters": {"id": ["ebeeedf1-aca2-451a-bdc0-35d536714888"]},
            "requiredFacets": [],
        },
    ).json()

    source.url = resp["items"][0]["distributions"][0]["downloadUrl"]
    return source

def transport_victoria_latest_resource(source: HttpSource) -> HttpSource:
    url = requests.get('https://opendata.transport.vic.gov.au/api/3/action/package_show?id=gtfs-schedule').json()['result']['resources'][0]['url']
    source.url = url + source.url
    return source


def tmlmobilidade_latest(source: HttpSource) -> HttpSource:
    """
    Pick the active operation GTFS plan published by the TML GO Hub for a network.

    source.url is the GO Hub plans endpoint for an organisation, with optional selector
    query parameters consumed here (not sent to the API):
      https://go.tmlmobilidade.pt/hub/api/v1/Y4FLB/plans?agency_code=59
    Use agency_name as well when an agency_code is reused by several networks in the
    same organisation (e.g. ?agency_code=1&agency_name=Transdev). plan_id is also
    supported to pin a specific active plan.
    """
    from urllib.parse import parse_qs, urlsplit, urlunsplit

    parts = urlsplit(source.url)
    params = parse_qs(parts.query)
    api_url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    response = requests.get(api_url, timeout=30)
    response.raise_for_status()

    active = [
        p for p in response.json().get("data", [])
        if p.get("is_active") and p.get("operation_gtfs_normalized_url")
    ]
    for field, value in (
        ("agency_code", params.get("agency_code", [None])[0]),
        ("agency_name", params.get("agency_name", [None])[0]),
        ("_id", params.get("plan_id", [None])[0]),
    ):
        if value is not None:
            active = [p for p in active if str(p.get(field)) == value]

    if not active:
        raise ValueError(f"No active TML GO Hub plan matches {source.url}")

    today = datetime.now().strftime("%Y%m%d")

    def rank(plan):
        start = str(plan.get("active_from") or "")
        end = str(plan.get("active_until") or "")
        return (start <= today <= end, start, end)

    source.url = max(active, key=rank)["operation_gtfs_normalized_url"]
    return source
