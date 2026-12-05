#!/usr/bin/env python3
"""Export embedded YouTube links from NTU OCW course pages to CSV."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen


COURSE_PAGE = "https://ocw.aca.ntu.edu.tw/courses/101S120/{index}"
NTU_DOMAIN = "https://ocw.aca.ntu.edu.tw"
COURSE_CODE = "101S120"
USER_AGENT = "ntu-ocw-youtube-link-exporter/1.0"


class CoursePageParser(HTMLParser):
    """Collect both video providers' details from one course-page response."""

    def __init__(self) -> None:
        super().__init__()
        self.youtube_sources: list[str] = []
        self.file_video_ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attributes = dict(attrs)
        if tag.lower() == "iframe":
            source = attributes.get("src")
            if source and ("youtube" in source.lower() or "youtu.be" in source.lower()):
                self.youtube_sources.append(source)
        elif tag.lower() == "a":
            href = attributes.get("href")
            if href:
                query = parse_qs(urlparse(href).query)
                if query.get("video_type") == ["file"]:
                    self.file_video_ids.extend(query.get("video_id", []))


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


def ntu_file_url(index: int, video_id: str) -> Optional[str]:
    """Build the NTU MP4 URL used by the page's 來源2 file-video option."""
    if not video_id.isdecimal():
        return None
    return (
        f"{NTU_DOMAIN}/uploads/course_item_file/file/{video_id}/"
        f"{COURSE_CODE}_YT{index:02d}V01.mp4"
    )


def find_video_links(index: int, timeout: float) -> tuple[Optional[str], Optional[str]]:
    """Return both links after fetching the course page exactly once."""
    parser = CoursePageParser()
    parser.feed(fetch_page(COURSE_PAGE.format(index=index), timeout))

    youtube_link = next(
        (link for source in parser.youtube_sources if (link := watch_url(source))), None
    )
    ntu_link = next(
        (link for video_id in parser.file_video_ids if (link := ntu_file_url(index, video_id))),
        None,
    )
    return youtube_link, ntu_link


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract YouTube and NTU file-video links from NTU OCW course pages."
    )
    parser.add_argument("--start", type=int, default=1, help="First page index (default: 1)")
    parser.add_argument("--end", type=int, default=205, help="Last page index (default: 205)")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("youtube_links.csv"),
        help="CSV destination (default: youtube_links.csv)",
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
            output, fieldnames=["index", "youtube_link", "ntu_link"]
        )
        writer.writeheader()
        for index in range(args.start, args.end + 1):
            try:
                youtube_link, ntu_link = find_video_links(index, args.timeout)
            except (HTTPError, URLError, TimeoutError, OSError) as error:
                failures += 1
                youtube_link = ntu_link = None
                print(f"{index}: request failed: {error}", file=sys.stderr)
            else:
                if youtube_link is None or ntu_link is None:
                    failures += 1
                    missing = []
                    if youtube_link is None:
                        missing.append("YouTube iframe")
                    if ntu_link is None:
                        missing.append("NTU file-video link")
                    print(f"{index}: missing {', '.join(missing)}", file=sys.stderr)
                else:
                    print(f"{index}: {youtube_link} | {ntu_link}", file=sys.stderr)
            writer.writerow(
                {
                    "index": index,
                    "youtube_link": youtube_link or "",
                    "ntu_link": ntu_link or "",
                }
            )

    if failures:
        print(f"Wrote {args.output} with {failures} missing or failed page(s).", file=sys.stderr)
    else:
        print(f"Wrote {args.output}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
