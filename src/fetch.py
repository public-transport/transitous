#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2023 Jonah Brüchert <jbb@kaidan.im>
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from metadata import TransitlandSource, MobilityDatabaseSource, HttpSource, \
    FtpSource, UrlSource, Source, Region
from pathlib import Path
from datetime import datetime, timezone
from utils import eprint, decrypt_if_necessary
from zipfile import ZipFile
from typing import Optional, Any, Iterable, IO
from zoneinfo import ZoneInfo
from enum import Enum
from license_expression import get_spdx_licensing, Licensing, ExpressionError
from urllib3.util import create_urllib3_context
from urllib3 import PoolManager
from requests.adapters import HTTPAdapter
from requests import Session

import argparse
import email.utils
import requests
import transitland
import mobilitydatabase
import json
import sys
import os
import subprocess
import shutil
import region_helpers
import io
import hashlib
import csv
import ftplib
import urllib
import time
import ssl

class LenientCipherAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        context = create_urllib3_context(ciphers="ALL:@SECLEVEL=1", cert_reqs=ssl.CERT_NONE)
        kwargs['ssl_context'] = context
        return super(LenientCipherAdapter, self).init_poolmanager(*args, **kwargs)

def validate_source_name(name: str):
    if " " in name:
        eprint(f"Error: Feed names must not contain spaces, found {name}.")
        sys.exit(1)

    if "_" in name:
        eprint(f"Error: Feed names must not contain underscores, found {name}.")
        sys.exit(1)

    if "/" in name:
        eprint(f"Error: Feed names must not contain slashes, found {name}.")
        sys.exit(1)


def validate_spdx_identifier(licensing: Licensing, spdx_identifier: str):
    try:
        licensing.validate_license_keys(licensing.parse(spdx_identifier))
    except ExpressionError as e:
        eprint(f"Error: {e}")
        sys.exit(1)


def parse_gtfs_csv(f: IO) -> csv.DictReader:
    header = list(map(lambda h: h.strip(), next(csv.reader(f))))
    return csv.DictReader(f, delimiter=",",
                          quotechar='"', fieldnames=header)


def get_feed_timezone(zip_file: ZipFile) -> Optional[str]:
    if "agency.txt" not in zip_file.namelist():
        return None

    with zip_file.open("agency.txt", "r") as a:
        with io.TextIOWrapper(a) as at:
            feedinforeader = parse_gtfs_csv(at)
            for row in feedinforeader:
                if "agency_timezone" in row \
                        and row["agency_timezone"]:
                    return row["agency_timezone"].strip()

    return None


class FeedValidity(Enum):
    EXPIRED = 1
    IN_FUTURE = 2
    CURRENTLY_VALID = 3


def parse_gtfs_date(date: str, feed_timezone: ZoneInfo) -> datetime:
    return datetime.strptime(date.strip(), "%Y%m%d") \
        .replace(tzinfo=feed_timezone)


def check_feed_already_valid(feed_info: Iterable[dict],
                             calendar: Iterable[dict],
                             calendar_dates: Iterable[dict],
                             feed_timezone: ZoneInfo) -> bool:
    # YYYYMMDD strings sort by date
    start_dates = [row["feed_start_date"].strip() for row in feed_info
                   if row.get("feed_start_date")]

    if not start_dates:
        start_dates = [
            min((row["start_date"].strip() for row in calendar), default=""),
            min((row["date"].strip() for row in calendar_dates
                 if row["exception_type"].strip() == "1"), default="")]

    start = min(filter(None, start_dates), default=None)
    if not start:
        return True

    return parse_gtfs_date(start, feed_timezone) \
        <= datetime.now(tz=feed_timezone)


def check_feed_not_expired(feed_info: Iterable[dict],
                           calendar: Iterable[dict],
                           calendar_dates: Iterable[dict],
                           feed_timezone: ZoneInfo):
    today = datetime.now(tz=feed_timezone)

    def feed_info_latest():
        date_rows = filter(lambda row: "feed_end_date" in row and row["feed_end_date"], feed_info)
        valid_entries = list(map(lambda row: parse_gtfs_date(row["feed_end_date"], feed_timezone), date_rows))
        if valid_entries:
            return max(valid_entries)
        else:
            return None

    def calendar_latest():
        valid_entries = list(map(
            lambda row:
                parse_gtfs_date(row["end_date"], feed_timezone),
            calendar))
        if valid_entries:
            return max(valid_entries)
        else:
            return None

    def calendar_dates_latest():
        valid_entries = list(map(
            lambda row:
                parse_gtfs_date(row["date"], feed_timezone),
            calendar_dates))
        if valid_entries:
            return max(valid_entries)
        else:
            return None

    feed_info_end = feed_info_latest()
    calendar_end = calendar_latest()
    calendar_dates_end = calendar_dates_latest()

    if feed_info_end:
        return feed_info_end >= today
    else:
        return calendar_end and calendar_end >= today or \
            calendar_dates_end and calendar_dates_end >= today


def check_feed_timeframe_valid(zip_file: ZipFile) -> FeedValidity:
    def read_file(name: str) -> Iterable[dict]:
        if name not in zip_file.namelist():
            return []

        a = zip_file.open(name, "r")
        at = io.TextIOWrapper(a)
        return parse_gtfs_csv(at)

    feed_info = list(read_file("feed_info.txt"))
    calendar = read_file("calendar.txt")
    calendar_dates = read_file("calendar_dates.txt")

    tz = get_feed_timezone(zip_file)

    if not tz:
        raise Exception("Could not check validity, because the time zone could not be detected")

    feed_timezone = ZoneInfo(tz)

    if not check_feed_already_valid(feed_info, read_file("calendar.txt"),
                                    read_file("calendar_dates.txt"),
                                    feed_timezone):
        return FeedValidity.IN_FUTURE

    if not check_feed_not_expired(feed_info, calendar, calendar_dates,
                                  feed_timezone):
        return FeedValidity.EXPIRED

    return FeedValidity.CURRENTLY_VALID


def is_expired(path: Path) -> bool:
    # Otherwise a feed that is always published before its first day
    # would never replace the old version
    with ZipFile(path) as z:
        return check_feed_timeframe_valid(z) == FeedValidity.EXPIRED


def download_http_source(
    dest_path: Path, source: HttpSource,
        session=requests.Session()) -> Optional[requests.Response]:
    """
    Performs the download of the source and returns the response.
    The urls will be tried in the following order: url_override, url, cache_url
    """
    request_options: dict[str, Any] = {
        "verify": not source.options.ignore_tls_errors,
        "timeout": 30
    }
    if source.options.ignore_tls_errors:
        session.mount("https://", LenientCipherAdapter())
    else:
        session.mount("https://", HTTPAdapter())

    headers = {}
    for key, value in source.options.headers.items():
        headers[key] = decrypt_if_necessary(value)
    if "user-agent" not in headers:
        headers["user-agent"] \
            = "Transitous GTFS Fetcher (https://transitous.org)"

    # Detect last modification time of local file
    last_modified = None
    if dest_path.exists():
        mtime = dest_path.stat().st_mtime
        last_modified = datetime.fromtimestamp(mtime,
                                               tz=timezone.utc)

    # Check if the last download was longer than the interval ago
    if source.options.fetch_interval_days and last_modified \
            and (datetime.now(tz=timezone.utc) - last_modified).days \
            < source.options.fetch_interval_days:
        return None

    urls_to_try: list[tuple[str, str]] = []
    # tuple unpacking needed to appease mypy
    for name, url in [
        ("url-override", source.url_override),
        ("url", source.url),
        ("cache-url", source.cache_url)
    ]:
        if url:
            urls_to_try.append((name, decrypt_if_necessary(url)))

    primary_url_name, primary_url = urls_to_try[0]

    errors = []
    while urls_to_try:
        name, url = urls_to_try.pop(0)
        try:
            last_modified_server = None
            if not source.options.method:
                # Fetch last modification time from the server
                server_headers = \
                    session.head(url, headers=headers,
                                allow_redirects=True,
                                **request_options).headers

                # If the server version is the one we have, return
                if "last-modified" in server_headers:
                    last_modified_server = email.utils.parsedate_to_datetime(
                        server_headers["last-modified"])

                    # The local file has the modification time of the server.
                    # An older file is new to us too, e.g. if the url changed,
                    # but a cache may just not be up to date.
                    if last_modified and (
                            last_modified_server == last_modified
                            or name == "cache-url"
                            and last_modified_server < last_modified):
                        return None

            # Tell the server not to send data if it is older
            # than what we have
            headers.pop("if-modified-since", None)
            if last_modified and not last_modified_server:
                headers["if-modified-since"] = last_modified \
                    .strftime("%a, %d %b %Y %X %Z")

            req = requests.Request(source.options.method or "GET", url, data=source.options.request_body, headers=headers).prepare()
            response = session.send(req, **request_options)

            # If the file was not modified, return
            if response.status_code == 304:
                return None

            # If the file was not successfully retrieved, throw
            if response.status_code != 200:
                raise Exception(f"Could not fetch file. HTTP Status code: {response.status_code}")

            # Try if response was zip
            # (some servers return html error page with code 200)
            ZipFile(io.BytesIO(response.content))

            # all errors checked, it worked
            if name != primary_url_name:
                eprint(f"Warning: Used {name} instead of {primary_url_name} ({primary_url}) because it was not reachable")

            return response
        except Exception as e:
            errors.append((name, e))

    raise Exception(errors)


def write_error_report(path: Path, errors: dict[str, str]):
    """
    Stores the errors of the latest run by source name, with the time since
    which the source has been failing in every run.
    """
    previous = {}
    if path.exists():
        with open(path, "r") as f:
            previous = json.load(f)

    now = datetime.now(tz=timezone.utc).isoformat(timespec="seconds")
    report = {}
    for name, message in errors.items():
        entry = previous.get(name, {"since": now, "runs": 0})
        report[name] = {"since": entry["since"],
                        "runs": entry["runs"] + 1,
                        "message": message}

    temp_file = path.parent / f".tmp-{path.name}"
    with open(temp_file, "w") as f:
        json.dump(report, f, indent=4, ensure_ascii=False)
    os.rename(temp_file, path)


class Fetcher:
    transitland_atlas: transitland.Atlas
    licensing: Licensing

    def __init__(self):
        self.transitland_atlas = transitland.Atlas.load(
            Path("transitland-atlas/"))
        self.mobility_database = None
        self.licensing = get_spdx_licensing()

    def resolve_database_sources(self, source: Source) -> Source:
        match source:
            case TransitlandSource():
                http_source = self.transitland_atlas.sources_by_id(source)
                if not http_source:
                    eprint("Error: Could not resolve", source.transitland_atlas_id)
                    sys.exit(1)

                return http_source[0]  # multi-source feeds only occur for GTFS-RT, which we don't handle here
            case MobilityDatabaseSource():
                if not self.mobility_database:
                    self.mobility_database = mobilitydatabase.Database.load()
                http_source = self.mobility_database.source_by_id(source)
                if not http_source:
                    eprint("Error: Could not resolve", source.mdb_id)
                    sys.exit(1)

                return http_source
            case _:
                return source


    # Returns whether something was downloaded
    def fetch_source(self, dest_path: Path, source: Source) -> bool:
        if source.spec != "gtfs" and source.spec != "gbfs" and source.spec != "netex":
            return False

        match source:
            case HttpSource():
                response = download_http_source(dest_path, source)

                # No request was made
                if not response:
                    return False

                last_modified_server = None

                # Update our last_modified_server information from the response
                # of the actual download.
                server_headers = response.headers
                if "last-modified" in server_headers:
                    last_modified_server = email.utils.parsedate_to_datetime(
                        server_headers["last-modified"])

                content: bytes
                url = source.url_override or source.url
                if "#" in url and url.partition("#")[2]:
                    # if URL contains #, treat the path after # as an embedded ZIP file
                    sub_path = url.partition("#")[2]
                    zipfile = ZipFile(io.BytesIO(response.content))

                    content = zipfile.read(sub_path)
                else:
                    content = response.content

                # Only write file if the new version changed. Helps to at least
                # skip postprocessing with servers that don't send a
                # last-modified header.
                if dest_path.exists() and not last_modified_server:
                    h = hashlib.new("sha256")
                    h.update(content)
                    digest = h.hexdigest()

                    with open(dest_path, "rb") as tfp:
                        new_digest = hashlib.file_digest(tfp, "sha256") \
                            .hexdigest()

                    if digest == new_digest:
                        return False

                with open(dest_path, "wb") as dest:
                    dest.write(content)

                # Set server mtime on local file
                if last_modified_server:
                    atime_mtime = (last_modified_server.timestamp(),
                                   last_modified_server.timestamp())
                    os.utime(dest_path, atime_mtime)

                return True
            case FtpSource():
                url = urllib.parse.urlsplit(source.url)
                ftp = ftplib.FTP(url.hostname)
                ftp.login()

                # check if file modification time has changed
                ftptime = ftp.voidcmd(f"MDTM {url.path}")[4:]
                mtime = time.mktime(time.strptime(ftptime, "%Y%m%d%H%M%S"))
                if dest_path.exists() and dest_path.stat().st_mtime == mtime:
                    return False

                ftp.retrbinary(f"RETR {url.path}", open(dest_path, 'wb').write)
                os.utime(dest_path, (mtime, mtime))
                return True

            case UrlSource():
                return False

        eprint("Unknown data source", source, file=sys.stderr)
        assert False

    def postprocess(self, source: Source,
                    input_path: Path, output_path: Path):
        temp_file = output_path.parent / f".tmp-{output_path.name}"
        shutil.copyfile(input_path, temp_file)

        if source.fix_csv_quotes and source.spec == "gtfs":
            subprocess.check_call(["./src/fix-csv-quotes.py", temp_file])

        if source.use_gtfsclean and source.spec == "gtfs":
            command = ["gtfsclean", str(temp_file),
                    "--fix-zip",
                    "--check-null-coords",
                    "--empty-agency-url-repl", "https://transitous.org",
                    "--output", str(temp_file)]
            if source.fix:
                command.append("--fix")
            if source.drop_too_fast_trips:
                command.append("--drop-too-fast-trips")
            if source.drop_shapes:
                command.append("--drop-shapes")
            if source.drop_agency_names:
                for agency in source.drop_agency_names:
                    command.append("--drop-agency-names")
                    command.append(agency)
            if source.keep_agency_names:
                for agency in source.keep_agency_names:
                    command.append("--keep-agency-names")
                    command.append(agency)
            if source.display_name_options:
                if source.display_name_options.copy_trip_names_matching:
                    command.append("--copy-trip-names-matching")
                    command.append(source.display_name_options.copy_trip_names_matching)
                if source.display_name_options.keep_route_names_matching:
                    command.append("--keep-route-names-matching")
                    command.append(source.display_name_options.keep_route_names_matching)
                if source.display_name_options.move_headsigns_matching:
                    command.append("--move-headsigns-matching")
                    command.append(source.display_name_options.move_headsigns_matching)
            if source.keep_additional_fields:
                command.append("--keep-additional-fields")

            subprocess.check_call(command)

        if source.spec == "gtfs":
            with ZipFile(file=open(temp_file, "rb")) as z:
                validity = check_feed_timeframe_valid(z)
                if validity == FeedValidity.IN_FUTURE \
                        and output_path.exists() \
                        and not is_expired(output_path):
                    eprint("Info: Feed not yet valid, using old version")
                    os.remove(temp_file)
                    return

                if validity == FeedValidity.EXPIRED:
                    if source.extend_calendar:
                        eprint("Warning: Feed is expired, the calendar will be extended beyond the specified end date")
                    else:
                        eprint("Error: Feed is expired, please consider " +
                        "removing or updating its source")
                        raise Exception("Feed is expired")

        os.rename(temp_file, output_path)

        ts = input_path.stat().st_mtime
        os.utime(output_path, (ts, ts))

    def fetch(self, metadata: Path) -> int:
        region = Region(json.load(open(metadata, "r")))
        metadata_filename = metadata.name
        region_name = metadata_filename[:metadata_filename.rfind('.')]

        errors: dict[str, str] = {}

        outdir = Path("out/")
        if not outdir.exists():
            os.mkdir(outdir)

        download_dir = Path("downloads/")
        if not download_dir.exists():
            os.mkdir(download_dir)

        for source in region.sources:
            if source.skip:
                if source.skip_reason != "":
                    print("Skipping " + region_name + "-" + source.name + ": " + source.skip_reason)
                else:
                    print("Skipping " + region_name + "-" + source.name)
                continue


            if source.license.spdx_identifier:
                validate_spdx_identifier(self.licensing, source.license.spdx_identifier)

            validate_source_name(source.name)
            download_name = f"{region_name}_{source.name}.{source.spec}.zip"


            print(f"Fetching {region_name}-{source.name}…")
            sys.stdout.flush()

            source = self.resolve_database_sources(source)

            # Nothing to download for realtime feeds
            if source.spec != "gtfs" and source.spec != "netex":
                continue

            download_path = download_dir.absolute() / download_name
            output_path = outdir.absolute() / download_name

            try:
                if source.function:
                    source = getattr(region_helpers, source.function)(source)

                new_data = self.fetch_source(download_path, source)
            except Exception as e:
                eprint(f"Error: Could not fetch {region_name}-{source.name}: {e}")
                errors[source.name] = str(e)
                continue

            # Nothing new was downloaded, and data is already processed
            if not new_data and output_path.exists() \
                    and download_path.stat().st_mtime <= output_path.stat().st_mtime:
                continue

            # Something new was downloaded or the data was previously not processed
            print(f"Postprocessing {region_name}-{source.name} with gtfsclean…")
            sys.stdout.flush()

            try:
                self.postprocess(source, download_path, output_path)
            except Exception as e:
                eprint(f"Error: Could not postprocess {region_name}-{source.name}: {e}")
                errors[source.name] = str(e)

            print()
            sys.stdout.flush()

        write_error_report(download_dir / f"{region_name}.errors.json", errors)

        return len(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Transitous GTFS feed fetcher and post-processor.')
    parser.add_argument('metadata_file', metavar='metadata-file', type=str, help='Region metadata file to fetch feeds from')
    arguments = parser.parse_args()

    fetcher = Fetcher()

    errors = fetcher.fetch(Path(arguments.metadata_file))
    if errors > 0:
        eprint(f"Error: {errors} errors occurred during fetching.")
        sys.exit(1)
