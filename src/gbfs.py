# SPDX-FileCopyrightText: 2026 Manuel de Prada Corral
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# License information published by GBFS feeds in system_information.json

import json
import requests
import threading
import time

from concurrent.futures import Future, wait
from license_expression import get_spdx_licensing, ExpressionError
from metadata import UrlSource
from typing import Any
from urllib.parse import urlsplit
from utils import eprint

# Seconds for all feeds together, unfinished ones are left without license
DEADLINE = 120
# some providers allow one request per second
RETRY_DELAY = 1.5
MAX_BYTES = 1024 * 1024
LICENSING = get_spdx_licensing()


def is_web_url(url: Any) -> bool:
    return isinstance(url, str) and url.startswith(("https://", "http://"))


def get_data(session: requests.Session, url: str) -> Any:
    if not is_web_url(url):
        raise ValueError("not a http(s) URL")

    for retries_left in [2, 1, 0]:
        with session.get(url, timeout=5, stream=True) as response:
            if response.status_code == 429 and retries_left:
                time.sleep(RETRY_DELAY)
                continue

            response.raise_for_status()
            return json.loads(response.raw.read(MAX_BYTES, decode_content=True))["data"]


# prefers English, for localized objects (v1, v2) and localized strings (v3)
def pick_language(entries: dict) -> Any:
    return entries["en"] if "en" in entries else next(iter(entries.values()))


def parse_license(info: dict) -> dict:
    result: dict[str, Any] = {}

    spdx_identifier = info.get("license_id")
    # single identifiers only, the website links them to spdx.org
    if isinstance(spdx_identifier, str) and spdx_identifier and " " not in spdx_identifier:
        try:
            parsed = LICENSING.parse(spdx_identifier)
            LICENSING.validate_license_keys(parsed)
            result["spdx_license_identifier"] = str(parsed)
        except ExpressionError:
            pass

    if is_web_url(info.get("license_url")):
        result["license_url"] = info["license_url"]

    name = info.get("attribution_organization_name")
    # a list of localized strings since v3, but some feeds have a plain string
    if name and isinstance(name, list):
        name = pick_language({n["language"]: n["text"] for n in name})
    if name and isinstance(name, str) and is_web_url(info.get("attribution_url")):
        result["attributions"] = [{"name": name, "url": info["attribution_url"]}]

    return result


def fetch_license(session: requests.Session, discovery_url: str) -> dict:
    data = get_data(session, discovery_url)
    # v3 lists the feeds directly, older versions per language
    feeds = data["feeds"] if "feeds" in data else pick_language(data)["feeds"]
    url = next(f["url"] for f in feeds
               if f["name"] in ["system_information", "system_information.json"])
    return parse_license(get_data(session, url))


def discover_licenses(sources: dict[str, UrlSource]) -> dict[str, dict]:
    futures: dict[Future, str] = {}
    # one thread per host, to not send requests to a server in parallel
    hosts: dict[str, list[tuple[Future, str]]] = {}

    for source_id, source in sources.items():
        # feeds that need credentials are left out
        if source.headers or not is_web_url(source.url):
            continue

        future: Future = Future()
        futures[future] = source_id
        hosts.setdefault(urlsplit(source.url).netloc, []).append((future, source.url))

    deadline = time.monotonic() + DEADLINE

    def work(queue: list[tuple[Future, str]]) -> None:
        session = requests.Session()
        session.headers["user-agent"] = "Transitous GTFS Fetcher (https://transitous.org)"
        for future, url in queue:
            if time.monotonic() > deadline:
                return

            try:
                future.set_result(fetch_license(session, url))
            except Exception as e:
                future.set_exception(e)

    # daemon threads, so a server that sends data very slowly can't delay the exit
    for queue in hosts.values():
        threading.Thread(target=work, args=(queue,), daemon=True).start()

    done, not_done = wait(futures, timeout=DEADLINE)

    results = {}
    for future in done:
        if future.exception():
            eprint(f"Warning: Could not get GBFS license of {futures[future]}: {future.exception()!r}")
        elif future.result():
            results[futures[future]] = future.result()

    if not_done:
        eprint(f"Warning: Timeout getting the GBFS license of {len(not_done)} feeds")

    return results
