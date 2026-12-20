# voice-gate

Checks a draft against your own writing and against how people wrote before ChatGPT, then flags the words, sentence shapes and habits that make it read machine-made.

voice-gate is a small Python script you run on your own machine. You build a baseline from writing you know is yours, such as old sent mail or documents from before you used AI tools, and then you check drafts against it. It looks at four things: phrases that machines overuse, words you never use, the shape of your sentences, and structure habits like dashes and three-item lists. It prints what it found and exits with a pass or a fail, so you can use it by hand or put it in a script.

Nothing leaves your computer. There's no service, no account and no network call.

## Install

You need Python 3.9 or newer and one package, `wordfreq`.

```
pip install wordfreq
```

`pyarrow` is only needed if you want to rebuild the public rates from parquet files yourself (see the end of this page). Then copy or clone this folder and run the script from inside it.

## Build your baseline

Gather writing that is yours and that you wrote without AI help. Older is better; anything from before November 2022 is ideal. Put it in a folder. The script reads:

- `.txt` and `.md` files, one piece of writing per file
- `.eml` files (it keeps only what you typed, and stops at the first quoted reply, forwarded block or sign-off)
- `.jsonl` files, one JSON object per line with a `"text"` field

Then run:

```
python voice_gate.py build --writing path/to/your/messages --signoff "Your Name"
```

If you have longer documents too, such as reports, letters or articles, add them with `--documents path/to/your/documents`. They get their own `document` voice.

The baseline is written to `baseline/profile.json`. Use `--profile` to put it somewhere else. It holds your word counts and your sentence-shape ranges, so treat it as private. The `.gitignore` in this folder keeps it out of git.

Each voice needs at least 30 pieces of 40 words or more before it gets shape ranges. You can lower that with `--min-texts`, but the ranges get less reliable as the sample shrinks. A few hundred messages works well.

The build sorts your messages into two voices by your own habits in each one. A message with frequent contractions or short average sentences counts as `casual`, and the rest count as `business`.

## Check a draft

```
python voice_gate.py check draft.txt --voice casual
python voice_gate.py check draft.txt --voice business
python voice_gate.py check - < draft.txt
```

Add `--json` for machine-readable output. The exit code is 0 for a pass, 1 when there's something to fix and 2 for an error.

If you haven't built a baseline yet, `--public-only` runs everything except the checks that need your own writing.

The output looks like this (an example, trimmed):

```
VOICE CHECK against your business writing: FIX THESE
  HARD   delve  ...ds you well. I wanted to delve into the numbers you sha...
  WORD   leverage: on the AI-tell watch list and you rarely or never use it
  SHAPE  commas per sentence: draft 2.4, your usual 0.3 to 1.9
  STRUCT em dashes: 4 in the draft (26.0 per 1,000 words); real pre-2023 writing topped out near 9.0
```

## What each finding means

**HARD** is a phrase that machine writing leans on hard, such as "delve," "it's important to note," "not just X, it's Y," "seamless" or "I hope this email finds you well." These are flagged every time, even if you've used them yourself, because readers now treat them as a sign. HARD also covers rhythm: four or more very short sentences in a row, and, in the business voice, stub sentences of four words or fewer. Any HARD finding fails the check.

**WORD** is a word that doesn't sound like you. There are two kinds. The first is a watch list of words AI text overuses, like "pivotal," "leverage," "foster" and "moreover." A watch-list word is allowed if you've used it at least three times in your own writing. The second is a long, uncommon word (nine letters or more, rare in general English according to wordfreq) that you've never used. Links, email addresses and domain names are skipped. Words in `known-terms.txt` are never flagged, so add the trade terms you have to use there. The check allows up to two WORD findings.

**SHAPE** compares the draft's sentence shape with the middle 90 percent of your own writing in the voice you picked: average sentence length, variety in length, share of short and long sentences, contractions, commas per sentence, questions, exclamations, semicolons, how often you say I, you and we, and paragraph length. It also flags three or more sentences that open with the same two words. Real writing drifts outside a range now and then, so the build measures how many SHAPE findings your own pieces usually get and allows that many.

**STRUCT** counts structure habits per 1,000 words: em dashes, stacked transition words, "not X, it's Y" pivots, three-item lists, bold markers, sentences that open with "However," and openers like "In today's world" or "With the rise of." The limit for each one is the higher of two numbers: the 99th percentile of pre-2023 public writing, and the 99th percentile of your own writing. One of anything is ordinary, so a habit is flagged only when it shows up at least twice and its rate passes that limit. This check runs on drafts of 150 words or more. Any STRUCT finding fails the check.

**NOTE** lines are information only and don't affect the result.

## The public baseline

The structure limits need a picture of how people wrote before generative AI. The rates shipped in `data/public-profile.json` come from two sources. The first is WikiText-103, a set of Wikipedia articles collected in 2016 (about 11,600 articles measured). The second is casual question-and-answer writing from three Stack Exchange sites, Seasoned Advice (cooking), Writing, and Personal Finance & Money, using only posts created before November 1, 2022 (about 28,000 posts measured). The file holds aggregate numbers only, percentiles of rates across those documents, and no text from either source. It's under CC BY-SA because both sources are. See `LICENSES-DATA.md` for the details, including the sources we measured but don't ship and why.

For each habit, the limit is the average of the two sources' 99th percentiles. That works out to about 9.0 em dashes, 5.6 transition words and 13.6 three-item lists per 1,000 words, where Wikipedia alone would allow 6.0, 3.5 and 11.8. Building your own baseline loosens each limit further, to whatever you yourself have reached, which is the point: the check should hold a draft to your habits, not to a reference collection's.

If you have your own copies of other pre-2023 collections and their terms allow your use, you can rebuild or add to the public rates:

```
python voice_gate.py build-public --source wiki wikitext-parquet path/to/wikitext.parquet --out data/public-profile.json
python voice_gate.py build-public --merge --source se stackexchange-xml path/to/folder/with/Posts.xml --before 2022-11-01
python voice_gate.py build-public --merge --source mymail folder path/to/old/mail
```

Source kinds are `wikitext-parquet`, `stackexchange-xml` (Posts.xml files from a Stack Exchange data dump; code and quotations are dropped), `parquet` (with `--column`), `enron-tar`, `blogs-zip` and `folder`. Check each dataset's license yourself before you share anything built from it.

## Limits

A pass lowers the risk that a draft reads as machine-made. It isn't proof that a person wrote it, and a fail isn't proof that a machine did. voice-gate is an editing aid, not an AI detector, and it shouldn't be used to judge anyone else's work.

It only knows what it counts. It doesn't understand meaning, tone or whether the draft is any good, and a draft can pass every check and still be flat or wrong. The phrase list and the watch list are English only and reflect what was common in AI writing in 2025 and 2026; both will need updating as the patterns move. The shape checks are only as good as the writing you feed the build, so a small or lopsided sample gives loose or odd ranges. wordfreq's frequency data stops around 2021 and won't be updated, which suits this job but means newer words read as rare.

## Related

The companion skill [human-ai-tells](https://github.com/jerry-curl/human-ai-tells) covers the same ground from the editing side: a catalog of the phrases and constructions that mark writing as machine-made, with guidance on rewriting them. voice-gate measures; human-ai-tells explains and fixes.

## Tests

```
python -m unittest discover tests -v
```

The tests check three sample drafts in `tests/samples` against `tests/expected.json`, run a build on a small fixture folder, and check that links and known terms are skipped.

## License

The code is MIT (see `LICENSE`). The shipped public rates in `data/public-profile.json` are CC BY-SA 4.0 (see `LICENSES-DATA.md`). Credits are in `NOTICE.md`.
