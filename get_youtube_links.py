#!/usr/bin/env python3
"""Export YouTube and NTU video links from NTU OCW course pages to CSV."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urljoin, urlparse
from urllib.request import Request, urlopen


COURSE_PAGE = "https://ocw.aca.ntu.edu.tw/courses/101S120/{index}"
USER_AGENT = "ntu-ocw-youtube-link-exporter/1.1"


class CoursePageParser(HTMLParser):
    """Collect the title, YouTube iframe, and 來源2 page from a course page."""

    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.youtube_sources: list[str] = []
        self.source_page_urls: list[str] = []
        self._in_title = False
        self._source_link_href: Optional[str] = None
        self._source_link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attributes = dict(attrs)
        tag = tag.lower()
        if tag == "h2" and "course-item-title" in attributes.get("class", "").split():
            self._in_title = True
        elif tag == "iframe":
            source = attributes.get("src")
            if source and ("youtube" in source.lower() or "youtu.be" in source.lower()):
                self.youtube_sources.append(source)
        elif tag == "a" and self._source_link_href is None:
            self._source_link_href = attributes.get("href")
            self._source_link_text = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._source_link_href is not None:
            self._source_link_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "h2":
            self._in_title = False
        elif tag == "a" and self._source_link_href is not None:
            link_text = "".join(self._source_link_text)
            if "來源2" in link_text and self._source_link_href:
                self.source_page_urls.append(self._source_link_href)
            self._source_link_href = None
            self._source_link_text = []


class SourcePageParser(HTMLParser):
    """Collect the first video source URL from a 來源2 page."""

    def __init__(self) -> None:
        super().__init__()
        self.source_urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag.lower() != "source":
            return
        source = dict(attrs).get("src")
        if source:
            self.source_urls.append(source)


def watch_url(frame_url: str) -> Optional[str]:
    """Convert a YouTube iframe URL into its canonical watch URL."""
    parsed = urlparse(frame_url)
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.strip("/")

    if host == "youtu.be" and path:
        video_id = path.split("/", 1)[0]
    elif host in {"youtube.com", "m.youtube.com", "youtube-nocookie.com"}:
        if path.startswith("embed/"):
            video_id = path.split("/", 1)[1].split("/", 1)[0]
        elif path == "watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            return None
    else:
        return None

    # YouTube IDs currently use this alphabet and are normally 11 characters.
    if re.fullmatch(r"[A-Za-z0-9_-]{6,}", video_id):
        return f"https://www.youtube.com/watch?v={video_id}"
    return None


def fetch_page(url: str, timeout: float) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        encoding = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(encoding, errors="replace")


def clean_text(parts: list[str]) -> str:
    """Collapse whitespace in text collected from HTML elements."""
    return " ".join("".join(parts).split())


def find_video_links(
    index: int, timeout: float
) -> tuple[str, Optional[str], Optional[str], Optional[str]]:
    """Return the title and video links after fetching both relevant pages."""
    course_page_url = COURSE_PAGE.format(index=index)
    parser = CoursePageParser()
    parser.feed(fetch_page(course_page_url, timeout))

    youtube_url = next(
        (link for source in parser.youtube_sources if (link := watch_url(source))), None
    )
    ntu_source_page_url = next(
        (urljoin(course_page_url, source_page) for source_page in parser.source_page_urls),
        None,
    )

    ntu_source_url = None
    if ntu_source_page_url:
        source_parser = SourcePageParser()
        source_parser.feed(fetch_page(ntu_source_page_url, timeout))
        ntu_source_url = next(
            (urljoin(ntu_source_page_url, source) for source in source_parser.source_urls),
            None,
        )

    return clean_text(parser.title_parts), youtube_url, ntu_source_page_url, ntu_source_url


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract YouTube and NTU file-video links from NTU OCW course pages."
    )
    parser.add_argument("--start", type=int, default=1, help="First page index (default: 1)")
    parser.add_argument("--end", type=int, default=205, help="Last page index (default: 205)")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("ntu_links.csv"),
        help="CSV destination (default: ntu_links.csv)",
    )
    parser.add_argument("--timeout", type=float, default=30, help="HTTP timeout in seconds")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.start < 1 or args.end < args.start or args.timeout <= 0:
        print("--start must be positive, --end must be >= --start, and --timeout must be positive.", file=sys.stderr)
        return 2

    args.output.parent.mkdir(parents=True, exist_ok=True)
    failures = 0
    with args.output.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output, fieldnames=["index", "title", "youtube_url", "ntu_source_url"]
        )
        writer.writeheader()
        for index in range(args.start, args.end + 1):
            try:
                title, youtube_url, ntu_source_page_url, ntu_source_url = find_video_links(
                    index, args.timeout
                )
            except (HTTPError, URLError, TimeoutError, OSError) as error:
                failures += 1
                title = youtube_url = ntu_source_page_url = ntu_source_url = None
                print(f"{index}: request failed: {error}", file=sys.stderr)
            else:
                missing = []
                if not title:
                    missing.append("title")
                if youtube_url is None:
                    missing.append("YouTube iframe")
                if ntu_source_page_url is None:
                    missing.append("來源2 page link")
                if ntu_source_url is None:
                    missing.append("NTU video source")
                if missing:
                    failures += 1
                    print(f"{index}: missing {', '.join(missing)}", file=sys.stderr)
                else:
                    print(f"{index}: {youtube_url} | {ntu_source_url}", file=sys.stderr)
            writer.writerow(
                {
                    "index": index,
                    "title": title or "",
                    "youtube_url": youtube_url or "",
                    "ntu_source_url": ntu_source_url or "",
                }
            )

    if failures:
        print(f"Wrote {args.output} with {failures} missing or failed page(s).", file=sys.stderr)
    else:
        print(f"Wrote {args.output}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
