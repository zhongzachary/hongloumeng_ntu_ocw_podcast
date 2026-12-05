# Apple Podcasts RSS requirements for this video-feed experiment

Researched 2026-11-30 against Apple Podcasts documentation only.

## Non-negotiable feed and host requirements

- The public feed must be RSS 2.0 and begin with the XML declaration plus the
  `itunes` and `content` namespaces shown in Apple's requirements.
- The feed, show cover, and every media enclosure must be publicly reachable
  without a password and support HTTP `HEAD` plus byte-range requests.
- Each item needs a unique, permanent `guid` and a unique `enclosure` with all
  three attributes: `url`, byte `length`, and MIME `type`. Do not reuse either
  a GUID or an enclosure URL.
- URLs and filenames must be ASCII-only. Dates must use RFC 2822 format and
  XML entities must be properly escaped.
- MP4 is an accepted RSS episode format, and Apple explicitly supports RSS
  video podcasts (MOV, MP4, and M4V).

Sources: [Podcast RSS feed requirements](https://podcasters.apple.com/support/823-podcast-requirements),
[Video podcasts using RSS](https://podcasters.apple.com/support/3684-video-podcasts),
and [Create an episode](https://podcasters.apple.com/support/825-how-to-create-an-episode).

## Feed content to generate

Use these channel fields: `title`, `link`, `description`, `language`,
`copyright`, `itunes:author`, `itunes:summary`, `itunes:explicit`,
`itunes:type`, `itunes:image`, and at least one correctly-cased
`itunes:category`. Apple calls out missing title, description, language,
explicit, and category tags as validation errors. For each item use `title`,
`guid`, `pubDate`, `description`, `enclosure`, `itunes:episodeType`,
`itunes:episode`, and `itunes:explicit`.

`itunes:owner` is deliberately omitted: Apple says it is no longer supported.
Episode duration is useful metadata but is not listed as a required RSS
enclosure component; correct byte length is required.

Source: [Apple's validation troubleshooting](https://podcasters.apple.com/support/829-validate-your-podcast)
and [technical updates](https://podcasters.apple.com/4115-technical-updates-for-hosting-providers).

## Values that cannot be safely invented

1. A stable public URL for the feed, required after the GitHub repository and
   Pages site exist.
2. A public direct URL for a square show-cover image. Apple requires it for
   publication; RSS show cover art must be a non-transparent PNG or JPG from
   1400x1400 through 3000x3000 px (3000x3000 preferred).
3. The chosen show title, author/attribution wording, category, and whether to
   mark the material explicit. Course source and license attribution should be
   verified rather than guessed.
4. Exact enclosure byte lengths for every MP4. These must be obtained from a
   successful public response before publication.

Source: [Show Cover requirements](https://podcasters.apple.com/support/5514-show-cover-template).

## Practical implication for the NTU experiment

The browser-captured 206 response establishes byte-range delivery in that
context, but Apple also requires public `HEAD` and range availability. Before
submitting, test the GitHub Pages feed by URL in Apple Podcasts, then validate
it in Apple Podcasts Connect. Apple documents that following by URL is a safe
pre-submission test and does not publish the show to the directory.

Source: [Test your podcast RSS feed](https://podcasters.apple.com/support/828-test-your-podcast).
