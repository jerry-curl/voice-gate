# Changelog

## 1.0.0 (2026-12-20)

First public release.

- `check` runs four kinds of checks on a draft: hard phrases, watch-list and rare words, sentence shape against your own ranges, and structure habits against pre-2023 public writing and your own writing.
- `build` makes a personal baseline from a folder of `.txt`, `.md`, `.eml` and `.jsonl` files, with quoted replies and sign-offs stripped from email.
- `build-public` rebuilds the public structure rates from datasets you download yourself.
- `--public-only` runs the check without a personal baseline.
- Links, email addresses and domain names are skipped by the word check, and `known-terms.txt` lists words that are never flagged.
- Ships public structure rates from two CC BY-SA sources: WikiText-103 (2016 Wikipedia articles) and three Stack Exchange sites (cooking, writing, personal finance) using posts created before November 1, 2022. Each limit is the average of the two sources' 99th percentiles. See `LICENSES-DATA.md` for the sources that were measured but left out.
- `build-public` reads Stack Exchange `Posts.xml` files (`stackexchange-xml`) with a `--before` date cutoff.
