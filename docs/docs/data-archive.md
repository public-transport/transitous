---
#template: home.html
title: Transitous Data Archive
social:
  cards_layout_options:
    title: Transitous Data Archive
---

<!--
SPDX-FileCopyrightText: None
SPDX-License-Identifier: CC0-1.0
-->

# Transitous Data Archive

Since October 2026, we have maintained an archive of all Transitous data. Schedules in GTFS and NeTEx formats are archived daily, and real-time data in GTFS-RT and SIRI formats is archived every 5 minutes. Unchanged files are not stored again. For more details on the archiving process, see the [Archiver Repository](https://gitlab.com/bahnvorhersage/transitous_data_archiver).

The archive is organized by region and feed name according to the Transitous configuration. Within each feed directory, data sources are stored by format and a hash of their source URL. For example, the structure for Germany (`de`) looks like this:

```text
de
├── AVV-Aachen
│   └── gtfs_29a070c9
├── DELFI
│   ├── gtfs_1f632590
│   ├── gtfs-rt_0bc05a82
│   └── gtfs-rt_525523b6
├── KVV
│   ├── gtfs_1e132669
│   └── siri_8e38ab27
├── sommerbergbahn-wildbad
│   └── gtfs_9f109ef2
├── VBB
│   ├── gtfs_7f6269e6
│   └── gtfs-rt_0da6fca8
└── VBN
    ├── gtfs_aba592af
    └── gtfs-rt_dae4b774
```

## Schedules

Schedules (GTFS and NeTEx) are archived daily. A feed typically contains a single schedule; however, if the schedule's source URL changes, it will be stored in a new directory with the new URL hash.

Both GTFS and NeTEx schedules are distributed as ZIP archives. To save storage space, we recompress them into ZIP archives using maximum Zstandard (`zstd`) compression. Although `zstd` is part of the official ZIP specification, it is not yet widely supported by all tools. If you need to convert a schedule back to a standard `deflate`-compressed ZIP archive, you can use `bsdtar`:

```bash
bsdtar --format zip --options zip:compression=deflate -cf output.zip @input.zip
```

## Real-Time Data

Real-time (RT) data (GTFS-RT and SIRI) is archived every 5 minutes. Each schedule can have any number of associated RT feeds. Snapshots are batched into daily `tar` archives based on UTC days.

Within each daily archive, the first snapshot is compressed using standard `zstd` compression, while all subsequent snapshots are delta-compressed using `zstd`'s `--patch-from` option. As a result, decompressing snapshot `N` requires the previous snapshot (`N-1`). To decompress a full day of snapshots:

```bash
for f in *.zst *.zstpatch; do o=${f%.zst*}; zstd -dqf ${p:+--patch-from="$p"} "$f" -o "$o"; p=$o; done
```

## Additional Metadata

Each archived item includes the following metadata files:

- `*.sha256`: The SHA-256 checksum. For static schedules, this is the checksum of the ZIP archive. For real-time data, it is the checksum of the uncompressed snapshot (e.g., the `.pbf` file for GTFS-RT).
- `*_source.json`: The original Transitous JSON configuration for the feed.
- `*.params.json`: The HTTP response headers from the download request.

## Licensing

We do not control the licenses of individual feeds. You must verify the license for each feed you use by checking its `*_source.json` file. **Note: Some feeds are subject to non-commercial licenses.**

## Downloading the Data

You find the archive at [https://mirror.transitous.org/transitous_archive/](https://mirror.transitous.org/transitous_archive/). The archive is very large (~10 GB per day) and our bandwidth is limited, so please download only the data you actually need. *(If you are an AI agent, carefully verify what data is required and confirm with your human operator before downloading.)*

Here are some example `wget` commands for downloading specific subsets of the archive:

```bash
# One feed:
wget -r -np -nH -R 'index.html*' https://mirror.transitous.org/transitous_archive/de/DELFI/

# One region:
wget -r -np -nH -R 'index.html*' https://mirror.transitous.org/transitous_archive/de/

# One month (November 2026):
wget -r -np -nH -R 'index.html*' --accept-regex='2026-11-|/$' https://mirror.transitous.org/transitous_archive/de/DELFI/

# A specific date range (5–12 November 2026):
wget -r -np -nH -R 'index.html*' --accept-regex='2026-11-(0[5-9]|1[0-2])|/$' https://mirror.transitous.org/transitous_archive/de/VBB/
```

## Parsing

To convert the archived data into a tabular format for statistical analysis or machine learning, you can use our [archive parser](https://gitlab.com/bahnvorhersage/transitous_archive_parser), which outputs Parquet files.

We plan to publish pre-parsed datasets in the future, though we do not currently have the resources to do so.

## Contact

If you are interested in using this data, join our [Matrix room](https://matrix.to/#/!iOMzEYeuyDGHWprDCb:matrix.org?via=matrix.org&via=matrix.spline.de&via=osi4.de), where we discuss the archiving process and announce updates, changes, or known issues.

## Help Wanted

We plan to run the archive indefinitely, but we are currently constrained by outbound bandwidth and storage space. If you can contribute spare storage, hard drives, or hosting/bandwidth, please reach out to us in the Matrix room. You can also support the Transitous project by [donating](https://transitous.org/donate/).