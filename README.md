# NTU OCW podcast feed

This repository contains a dependency-free `uv` script that generates an Apple
Podcasts-compatible RSS video feed for the first NTU OCW MP4 links in
`ntu_links.csv` (176 by default, or fewer with `--count`). The script uses
the NTU URLs as enclosures, and checks each URL with `HEAD` and
`Range: bytes=0-0` before writing the feed. It will not write an RSS file with
guessed byte lengths.

The feed and cover URLs are intentionally supplied at generation time because a
GitHub username, repository name, branch, and Pages URL are not known from the
CSV. For GitHub Pages, convert the supplied cover to `cover.jpg`, then run:

```bash
uv run python generate_podcast_rss.py \
  --public-base-url https://USERNAME.github.io/REPOSITORY \
  --start-date 2026-12-05
```

This writes `podcast.xml`. If the feed is served from the repository's raw
content URL instead, pass that URL as `--public-base-url`. The default show
metadata identifies the series as `紅樓夢｜Red Chamber Dreams`, attributes it to
NTU OpenCourseWare, uses the `Education` category, and marks it non-explicit.

`--start-date` supplies deterministic synthetic publication dates because the
source CSV does not include episode release dates. Change the show metadata with
`--title`, `--author`, `--category`, and `--explicit` when the verified course
metadata calls for different values.

The source MP4 host must remain public and support `HEAD` and byte ranges after
the feed is published. Apple can validate the feed by URL before directory
submission.

## Link exporter

This dependency-free Python script downloads course pages `1` through `205` for
`101S120`, finds the title and embedded YouTube iframe, follows the `來源2`
video page, and extracts its MP4 `<source>` URL into a CSV.

```bash
uv run python get_youtube_links.py
```

The default output is `ntu_links.csv`, with `index`, `title`, `youtube_url`, and
`ntu_source_url` columns.
Use `--start`, `--end`, and `--output` to limit a run or choose its destination:

```bash
uv run python get_youtube_links.py --start 1 --end 1 --output sample.csv
```
