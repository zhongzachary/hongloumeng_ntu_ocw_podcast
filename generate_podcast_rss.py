#!/usr/bin/env python3
"""Generate an Apple Podcasts-compatible RSS video feed from NTU MP4 links."""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


MAX_EPISODES = 176
ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"
SOURCE_COURSE_URL = "https://ocw.aca.ntu.edu.tw/courses/101S120"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/3.0/tw/"
USER_AGENT = "hongloumeng-ntu-ocw-podcast-rss/1.0"

ET.register_namespace("itunes", ITUNES_NS)
ET.register_namespace("content", CONTENT_NS)


@dataclass(frozen=True)
class Episode:
    index: int
    title: str
    source_url: str
    byte_length: int


def itunes(tag: str) -> str:
    return f"{{{ITUNES_NS}}}{tag}"


def content(tag: str) -> str:
    return f"{{{CONTENT_NS}}}{tag}"


def add_text(parent: ET.Element, tag: str, value: str) -> ET.Element:
    element = ET.SubElement(parent, tag)
    element.text = value
    return element


def public_url(value: str, option_name: str) -> str:
    """Validate an absolute ASCII HTTP(S) URL suitable for a public feed."""
    try:
        value.encode("ascii")
    except UnicodeEncodeError as error:
        raise ValueError(f"{option_name} must contain ASCII characters only") from error

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{option_name} must be an absolute HTTP(S) URL: {value}")
    return value


def base_url(value: str) -> str:
    value = public_url(value.rstrip("/"), "--public-base-url")
    return value


def read_first_episodes(csv_path: Path, count: int) -> list[tuple[int, str, str]]:
    """Read the requested first numbered rows with titles and NTU URLs."""
    episodes: list[tuple[int, str, str]] = []
    with csv_path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        required = {"index", "title", "ntu_source_url"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{csv_path} is missing CSV columns: {', '.join(sorted(missing))}")

        for row in reader:
            if len(episodes) == count:
                break
            try:
                index = int((row.get("index") or "").strip())
            except ValueError as error:
                raise ValueError(f"Invalid episode index in {csv_path}: {row.get('index')!r}") from error
            title = (row.get("title") or "").strip()
            if not title:
                raise ValueError(f"Episode {index} has an empty title")
            source_url = (row.get("ntu_source_url") or "").strip()
            if not source_url:
                raise ValueError(f"Episode {index} has an empty ntu_source_url")
            public_url(source_url, f"episode {index} ntu_source_url")
            episodes.append((index, title, source_url))

    if len(episodes) < count:
        raise ValueError(f"{csv_path} contains only {len(episodes)} usable episodes; {count} are required")

    indexes = [index for index, _, _ in episodes]
    if indexes != list(range(1, count + 1)):
        raise ValueError(f"The first {count} CSV rows must be episodes 1 through {count}")
    if len({url for _, _, url in episodes}) != count:
        raise ValueError(f"The first {count} episodes must have unique enclosure URLs")
    return episodes


def request_headers(url: str, method: str, headers: dict[str, str] | None = None):
    request_headers = {"User-Agent": USER_AGENT, "Accept": "video/mp4, */*"}
    if headers:
        request_headers.update(headers)
    return Request(url, headers=request_headers, method=method)


def media_length_and_range(url: str, timeout: float) -> int:
    """Return the exact byte length after checking HEAD and one-byte ranges."""
    try:
        with urlopen(request_headers(url, "HEAD"), timeout=timeout) as response:
            if response.status != 200:
                raise ValueError(f"HEAD returned HTTP {response.status}")
            content_length = response.headers.get("Content-Length")
            content_type = response.headers.get_content_type()
            if not content_length or not content_length.isdigit():
                raise ValueError("HEAD did not return a numeric Content-Length")
            if content_type != "video/mp4":
                raise ValueError(f"HEAD returned Content-Type {content_type!r}, expected 'video/mp4'")
            length = int(content_length)
            if length <= 0:
                raise ValueError("Content-Length must be positive")
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise ValueError(f"HEAD request failed: {error}") from error

    try:
        with urlopen(
            request_headers(url, "GET", {"Range": "bytes=0-0"}), timeout=timeout
        ) as response:
            content_range = response.headers.get("Content-Range", "")
            if response.status != 206 or not content_range.startswith(f"bytes 0-0/{length}"):
                raise ValueError(
                    f"range request returned HTTP {response.status} with Content-Range {content_range!r}"
                )
            if response.read(1) == b"":
                raise ValueError("range request returned no data")
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise ValueError(f"range request failed: {error}") from error
    return length


def parse_start_date(value: str) -> datetime:
    try:
        start = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an ISO date such as 2026-12-05") from error
    return datetime.combine(start, time.min, tzinfo=timezone.utc)


def episode_description(index: int) -> str:
    return (
        f"紅樓夢（Red Chamber Dreams），第 {index:02d} 講。"
        f" Video source: National Taiwan University OpenCourseWare."
        f" This recording is shared under CC BY-NC-SA 3.0 Taiwan: {LICENSE_URL}."
        " The MP4 is used as provided; no other changes were made."
    )


def build_feed(
    episodes: Iterable[Episode],
    *,
    cover_url: str,
    start_date: datetime,
    show_title: str,
    author: str,
    explicit: str,
    category: str,
) -> ET.ElementTree:
    rss = ET.Element(
        "rss",
        {"version": "2.0"},
    )
    channel = ET.SubElement(rss, "channel")
    add_text(channel, "title", show_title)
    add_text(channel, "link", SOURCE_COURSE_URL)
    add_text(
        channel,
        "description",
        (
            "NTU OpenCourseWare video lectures for 紅樓夢（Red Chamber Dreams）。"
            f" Source course: {SOURCE_COURSE_URL}."
            f" Shared under CC BY-NC-SA 3.0 Taiwan: {LICENSE_URL}."
            " This feed is an independent experiment and does not imply endorsement by NTU."
        ),
    )
    add_text(channel, "language", "zh-TW")
    add_text(channel, "copyright", "National Taiwan University OpenCourseWare")
    add_text(channel, itunes("author"), author)
    add_text(channel, itunes("summary"), "NTU OpenCourseWare video lectures on 紅樓夢（Red Chamber Dreams）。")
    add_text(channel, itunes("explicit"), explicit)
    add_text(channel, itunes("type"), "episodic")
    ET.SubElement(channel, itunes("image"), {"href": cover_url})
    category_element = ET.SubElement(channel, itunes("category"), {"text": category})
    category_element.tail = "\n"

    for episode in episodes:
        item = ET.SubElement(channel, "item")
        add_text(item, "title", episode.title)
        guid = add_text(item, "guid", f"urn:ntu-ocw:101S120:episode:{episode.index:02d}")
        guid.set("isPermaLink", "false")
        published = start_date + timedelta(days=episode.index - 1)
        add_text(item, "pubDate", format_datetime(published, usegmt=True))
        description = episode_description(episode.index)
        add_text(item, "description", description)
        add_text(item, content("encoded"), description)
        ET.SubElement(
            item,
            "enclosure",
            {"url": episode.source_url, "length": str(episode.byte_length), "type": "video/mp4"},
        )
        add_text(item, itunes("episodeType"), "full")
        add_text(item, itunes("episode"), str(episode.index))
        add_text(item, itunes("explicit"), explicit)

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    return tree


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate the first 176 NTU OCW MP4 episodes as an Apple Podcasts RSS feed."
    )
    parser.add_argument("--input", type=Path, default=Path("ntu_links.csv"), help="Input CSV (default: ntu_links.csv)")
    parser.add_argument("--output", type=Path, default=Path("podcast.xml"), help="RSS output (default: podcast.xml)")
    parser.add_argument(
        "--count",
        type=int,
        default=MAX_EPISODES,
        help=f"Number of episodes from the beginning (default: {MAX_EPISODES}, maximum: {MAX_EPISODES})",
    )
    parser.add_argument(
        "--public-base-url",
        required=True,
        help="Public directory URL containing podcast.xml and cover.jpg, without a trailing slash",
    )
    parser.add_argument("--cover-url", help="Override the cover URL; defaults to PUBLIC_BASE_URL/cover.jpg")
    parser.add_argument("--timeout", type=float, default=30, help="HTTP timeout for each media check (default: 30 seconds)")
    parser.add_argument(
        "--start-date",
        type=parse_start_date,
        default=datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0),
        help="Synthetic first publication date in ISO format; CSV has no release dates (default: today UTC)",
    )
    parser.add_argument("--title", default="紅樓夢｜Red Chamber Dreams", help="Show title")
    parser.add_argument("--author", default="國立臺灣大學開放式課程", help="Show author/attribution")
    parser.add_argument("--category", default="Education", help="iTunes category (default: Education)")
    parser.add_argument("--explicit", choices=("true", "false"), default="false", help="Whether the show contains explicit material")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.timeout <= 0 or not 1 <= args.count <= MAX_EPISODES:
        print(f"--timeout must be positive and --count must be between 1 and {MAX_EPISODES}", file=sys.stderr)
        return 2

    try:
        public_base = base_url(args.public_base_url)
        cover_url = public_url(args.cover_url or f"{public_base}/cover.jpg", "--cover-url")
        source_rows = read_first_episodes(args.input, args.count)
        episodes: list[Episode] = []
        for index, title, source_url in source_rows:
            print(f"Checking episode {index:02d}: {source_url}", file=sys.stderr)
            byte_length = media_length_and_range(source_url, args.timeout)
            episodes.append(Episode(index, title, source_url, byte_length))
            print(f"  {byte_length:,} bytes", file=sys.stderr)

        tree = build_feed(
            episodes,
            cover_url=cover_url,
            start_date=args.start_date,
            show_title=args.title,
            author=args.author,
            explicit=args.explicit,
            category=args.category,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        tree.write(args.output, encoding="utf-8", xml_declaration=True)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"Wrote {args.output} with {len(episodes)} episodes.", file=sys.stderr)
    print(f"Feed URL: {public_base}/podcast.xml", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
