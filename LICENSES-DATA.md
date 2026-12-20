# Data sources and licenses

voice-gate ships one data file, `data/public-profile.json`. It holds aggregate numbers only: for each structure habit (em dashes, transition words, three-item lists and so on), the 50th, 90th, 95th and 99th percentile of its rate per 1,000 words across a collection of documents. It contains no text, no sentences and no word lists from any source.

The tool was first built against four public collections written before 2023, and a fifth (Stack Exchange) was added for casual writing. Each one's terms were checked at the place it is published (December 2026), and a source's rates are shipped only when its license clearly allows redistribution of material derived from it. Where the terms are unclear or limited to non-commercial use, the rates are left out. You can still rebuild them for your own use with `build-public` if your use fits their terms.

## Included

### WikiText-103 (Wikipedia Good and Featured articles, collected 2016)

- Origin: https://huggingface.co/datasets/Salesforce/wikitext
- Paper: Merity, Xiong, Bradbury and Socher (2016), "Pointer Sentinel Mixture Models," https://arxiv.org/abs/1609.07843
- License: Creative Commons Attribution-ShareAlike. The dataset card lists CC BY-SA 3.0 and GFDL, and its licensing section links the CC BY-SA 4.0 terms. The underlying text is by Wikipedia contributors.
- Rates included: yes. About 11,600 articles from the first training shard, measured after undoing the dataset's tokenization (for example " @-@ " back to "-" and " , " back to ", ").
- License of the shipped rates: because they are derived from CC BY-SA material, `data/public-profile.json` (which also holds the Stack Exchange rates below) is released under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/), with attribution to the WikiText-103 authors and Wikipedia contributors. CC BY-SA 3.0 allows adaptations to be shared under a later version with the same elements. The MIT license on the code does not apply to this file.

### Stack Exchange data dump, October 5, 2022 (posts created before November 1, 2022)

- Origin: https://archive.org/details/stackexchange_20221005, a copy of the official Stack Exchange dump of 2022-10-05 (creator listed as Stack Exchange, Inc.), mirrored on archive.org because the main `stackexchange` item is overwritten with each new dump.
- License: the dump's own `license.txt` (https://archive.org/download/stackexchange_20221005/license.txt) says "All user content contributed to the Stack Exchange network is cc-by-sa 3.0 licensed, intended to be shared and remixed," and links https://creativecommons.org/licenses/by-sa/3.0/. Stack Exchange moved new contributions to CC BY-SA 4.0 in 2018, so newer posts in the dump carry 4.0. The item's description notes that which version applies to a given post can be unclear. Either way it is CC BY-SA, which allows adaptations to be shared with attribution under the same license.
- Terms on the dump itself: `license.txt` asks that any use of the content show it as coming from the Stack Exchange Network, link each original question, and name and link each author. Those requirements attach to reproducing posts. This file reproduces no posts, titles or names, only percentiles of rates, so the attribution given here is to the network and the three sites as a whole. Later dumps (from 2023 on) moved behind a sign-in with different terms; this October 2022 dump predates that.
- Sites used: Seasoned Advice (https://cooking.stackexchange.com), Writing (https://writers.stackexchange.com) and Personal Finance & Money (https://money.stackexchange.com). They were picked for everyday, general-interest writing and modest download size.
- Date cutoff: only questions and answers with a CreationDate before 2022-11-01.
- Processing: HTML stripped; code blocks, preformatted text and block quotations removed so only each author's own prose is measured; posts under 40 words skipped. 20,000 texts were read from each site (60,000 in all), and the 28,273 that run 120 to 4,000 words were measured, the same length window used for every source.
- Attribution: content from the Stack Exchange Network, https://stackexchange.com, by the users of the three sites above.
- Rates included: yes, released under CC BY-SA 4.0 along with the WikiText-103 rates.

## Excluded

### Enron email, sent mail 1999 to 2002 (CMU, May 7, 2015 version)

- Origin: https://www.cs.cmu.edu/~enron/
- License: none stated. The CMU page explains that the Federal Energy Regulatory Commission made the mail public during its investigation and asks users to respect the privacy of the people involved, but it gives no license or terms. Public-domain status is claimed by secondary sources (for example https://en.wikipedia.org/wiki/Enron_Corpus), not by FERC or CMU.
- Rates included: no. The terms are unclear at the origin, so the rates are left out under the rule above.

### Blog Authorship Corpus, 2004 (Schler, Koppel, Argamon and Pennebaker)

- Origin: https://u.cs.biu.ac.il/~koppel/BlogCorpus.htm (mirror used for download: https://huggingface.co/datasets/barilan/blog_authorship_corpus)
- License: "The corpus may be freely used for non-commercial research purposes." The mirror's license field reads "unknown."
- Rates included: no. Non-commercial only.

### CC-News, 2016 to 2019 (news articles from the Common Crawl news crawl)

- Origin: https://huggingface.co/datasets/vblagoje/cc_news, drawn from Common Crawl (https://commoncrawl.org/terms-of-use)
- License: the dataset card's license field reads "unknown" and its licensing section reads "More Information Needed." Common Crawl's terms say crawled content may carry its own owners' terms and that users must respect third-party copyright. The articles belong to their publishers.
- Rates included: no. The terms are unclear.

### Your own writing

The original build also measured its author's own writing. Personal baselines are never shipped. When you run `build`, your own rates are written to your own `baseline/profile.json`, which stays on your machine and is excluded from git.

## Word frequencies

The rare-word check uses the `wordfreq` package, which you install separately. It is not bundled here. Its code is under the Apache 2.0 license and its data files may be redistributed under CC BY-SA 4.0, with additional credit terms for some sources. See https://github.com/rspeer/wordfreq and `NOTICE.md`.
