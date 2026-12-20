# Notice

voice-gate is released under the MIT license (see `LICENSE`). It depends on, or was built with, the work below.

## wordfreq

The rare-word check calls `wordfreq` by Robyn Speer, installed separately with pip and not bundled here.

- https://github.com/rspeer/wordfreq
- Code: Apache License 2.0
- Data: may be redistributed under Creative Commons Attribution-ShareAlike 4.0. Its sources carry their own credit terms. Among them, wordfreq and code derived from it must credit the SUBTLEX authors, and Google Books Ngram Viewer asks for acknowledgement with a link to http://books.google.com/ngrams. The full list is in the wordfreq README.
- wordfreq's frequencies are a snapshot of language use through about 2021, and its author has said the data is unlikely to be updated.

## WikiText-103

The shipped structure rates in `data/public-profile.json` are derived in part from WikiText-103.

- Stephen Merity, Caiming Xiong, James Bradbury and Richard Socher. 2016. "Pointer Sentinel Mixture Models." https://arxiv.org/abs/1609.07843
- Dataset: https://huggingface.co/datasets/Salesforce/wikitext
- Text by Wikipedia contributors, under CC BY-SA.
- The derived rates are released under CC BY-SA 4.0. See `LICENSES-DATA.md`.

## Stack Exchange

The shipped structure rates are also derived from the Stack Exchange data dump of October 5, 2022.

- Source: content from the Stack Exchange Network, https://stackexchange.com, written by the users of Seasoned Advice (https://cooking.stackexchange.com), Writing (https://writers.stackexchange.com) and Personal Finance & Money (https://money.stackexchange.com).
- Dump: https://archive.org/details/stackexchange_20221005
- License: CC BY-SA 3.0 per the dump's license.txt, with newer posts under CC BY-SA 4.0. Only aggregate rates are included, no post text, titles or author names.

## Sources measured but not shipped

The Enron email collection (CMU), the Blog Authorship Corpus (Schler, Koppel, Argamon and Pennebaker, 2006) and CC-News were used while developing the method. Their rates are not included in this repository; `LICENSES-DATA.md` explains why. If you rebuild rates from them with `build-public`, cite them as their publishers ask. The Blog Authorship Corpus asks that publications cite: J. Schler, M. Koppel, S. Argamon and J. Pennebaker (2006), "Effects of Age and Gender on Blogging," AAAI Spring Symposium on Computational Approaches for Analyzing Weblogs.

## Companion project

The phrase list and watch list overlap with the human-ai-tells skill, https://github.com/jerry-curl/human-ai-tells, which catalogs machine-writing tells and how to rewrite them.
