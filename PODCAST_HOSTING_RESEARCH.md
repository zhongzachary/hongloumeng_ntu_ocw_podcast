# Podcast hosting research

Research date: 2026-11-30.

## Recommendation

Host the RSS feed on GitHub Pages and host the converted MP3s in a Cloudflare R2
bucket exposed through a custom domain. This is the cheapest dependable setup for
the first ten lectures: R2's free allowance covers 10 GB-month of standard
storage and 10 million reads per month, and it charges no Internet egress.
Beyond that allowance, standard storage is $0.015/GB-month; a domain is the
only likely fixed cost. The `r2.dev` URL is unsuitable for a real podcast,
because Cloudflare says it is rate-limited and for development only.

Host `feed.xml` at a stable URL such as
`https://<account>.github.io/<repository>/feed.xml` and put the MP3 object URLs
from the R2 custom domain in each enclosure. GitHub Pages is well suited to the
small, static XML file, but not to the audio: Pages has a 1 GB published-site
limit and a 100 GB/month soft bandwidth limit.

Sources: [R2 pricing](https://developers.cloudflare.com/r2/pricing/),
[R2 public-bucket guidance](https://developers.cloudflare.com/r2/buckets/public-buckets/),
and [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits).

## Treat direct NTU MP4 enclosures as an experiment, not the dependable default

There are two separate reasons:

1. An MP4 enclosure is a *video* podcast, not the requested audio podcast.
   Apple does support MP4 video episodes in an RSS feed, and Pocket Casts also
   supports standard MP4 video. That is useful for a private experiment, but it
   does not provide the broad, audio-first client compatibility of `audio/mpeg`
   (MP3) or `audio/mp4` (AAC/M4A). Apple explicitly says RSS-feed audio must be
   MP3 or AAC and recommends AAC in an MP4 container for efficient streaming.
2. A browser request to the first NTU MP4 on 2026-12-01 successfully returned
   **HTTP 206** with `Content-Range` and `Content-Type: video/mp4`, so the
   origin does support byte ranges for that browser context. However, `HEAD`
   and ranged `GET` requests from non-browser clients received a Cloudflare
   challenge, including one that supplied the course-page `Referer`. Podcast
   directories and apps retrieve enclosures from their own servers without a
   user's browser challenge state. Thus a feed using these URLs may work, but
   cannot be assumed dependable until it has been tested in each target app.

Sources: [Apple audio requirements](https://podcasters.apple.com/support/893-audio-requirements),
[Apple video podcasts using RSS](https://podcasters.apple.com/support/3684-video-podcasts),
[Apple RSS requirements](https://podcasters.apple.com/support/823-podcast-requirements),
and [Pocket Casts video support](https://support.pocketcasts.com/knowledge-base/video-podcasts/).

## RSS requirements that affect the design

- Apple permits self-generated, self-hosted RSS feeds. The feed must be public,
  RSS 2.0, and include artwork and at least one episode.
- Each episode needs a unique `guid` and a unique `enclosure` whose `url`,
  byte `length`, and MIME `type` are present. Use `type="audio/mpeg"` for the
  MP3s produced by `yt-dlp -t mp3`.
- The MP3 object URL must remain stable. Before publishing, verify it returns
  the correct `Content-Type`, a `Content-Length`, and accepts `HEAD` and a
  `Range: bytes=...` request.

For example, the completed feed should contain an enclosure like:

```xml
<enclosure
  url="https://audio.example.org/101S120-001.mp3"
  length="12345678"
  type="audio/mpeg" />
```

Apple's [RSS requirements](https://podcasters.apple.com/support/823-podcast-requirements)
and [validation guide](https://podcasters.apple.com/support/829-validate-your-podcast)
are the implementation checklist.

## Alternatives and tradeoffs

| Setup | Cost | Fit |
| --- | --- | --- |
| GitHub Pages feed + direct NTU MP4 | $0 | Viable as a video-podcast experiment: browser range delivery works, but Cloudflare challenges non-browser requests. Test in every target app before relying on it. |
| GitHub Pages feed + R2 MP3 objects on a custom domain | Usually $0 for the first 10 GB, then usage-based | Recommended: stable URLs, no egress bill, and independent of NTU availability. |
| GitHub Pages for both feed and MP3s | $0 initially | Avoid: the 1 GB site and 100 GB/month soft limits are a poor fit for podcast media and listener downloads. |
| Managed podcast host | May be free or paid, depending on provider | Simplest publishing workflow, but assess its current limits, terms, analytics/ads, and whether its use stays non-commercial before choosing it. |

## CC BY-NC-SA 3.0 Taiwan checklist

The license permits sharing and adaptation, subject to attribution,
non-commercial use, and ShareAlike. Treat MP3 conversion and editing as an
adaptation unless specialist advice says otherwise, then publish the converted
audio and feed metadata under **CC BY-NC-SA 3.0 Taiwan** as well. Keep these
items in the show description and each episode description:

- course title, original author/instructor and NTU OCW attribution information
  supplied with the work;
- source course-page URL;
- the license name and link:
  `https://creativecommons.org/licenses/by-nc-sa/3.0/tw/`;
- a clear notice such as “Audio converted from the original video; no other
  changes made”; and
- no ads, paid access, sponsorship, or other monetization without separately
  assessing permission. Do not imply NTU or the instructor endorses the feed.

The license also warns that other rights can still apply, so confirm that the
course page actually applies this license to the particular recordings before
publishing. This is practical licensing guidance, not legal advice.

Source: [CC BY-NC-SA 3.0 Taiwan deed](https://creativecommons.org/licenses/by-nc-sa/3.0/tw/deed.en).
