# Benchmarks

Corpus: 6 real/synthetic books, 1343 pages total (Pride and Prejudice 245p EN, Moby Dick 379p EN, A Tale of Two Cities 265p EN, Candide 76p FR, Faust 311p DE, synthetic Arabic book 67p), plus 2 noisy scanned PDFs (30p EN, 12p AR) for the OCR path. Gold questions are generated from the recorded page map of each document, so page-level hit rate is exact.

Method: for each document, sample pages, take a line, keep 6 distinctive content words as the "question", gold answer = that line's page. top1 = first quote is on the gold page, top3 = gold page within the first 3 quotes. Junk = gibberish questions that must be refused.

## Round 1: dense hashed lexical vectors (8192 dims, signed hashing)

```
top1_rate: 0.378   top3_rate: 0.595   junk_rejected: 3/3
build_total_s: 4.98   peak_mem_mb: 185.4
```

Diagnosis: 55% bucket occupancy made collisions dominate; short chunks beat long correct chunks on cosine.

## Round 2: exact sparse features + BM25 (k1=1.5, b=0.75), whole-word match required

```
pride_and_prejudice: top1 5/7 top3 7/7 build 0.9s avg 5.6ms
moby_dick:           top1 8/8 top3 8/8 build 1.6s avg 11.8ms
tale_of_two_cities:  top1 5/7 top3 7/7 build 1.0s avg 21.4ms
candide_fr:          top1 6/6 top3 6/6 build 0.3s avg 22.2ms
faust_de:            top1 1/1 top3 1/1 build 0.5s avg 152.6ms (1 question only)
arabic_synthetic:    top1 2/8 top3 6/8 build 0.3s avg 17.6ms

build_total_s: 5.6   peak_mem_mb: 237.0   mem_delta_mb: 174.7
questions: 37   top1_rate: 0.73   top3_rate: 0.946   junk_rejected: 3/3
```

Fixes this round: exact 64-bit feature ids (no collisions), BM25 ranking instead of cosine, whole-word match requirement (character n-grams alone no longer answer gibberish questions).

## Known gaps (next rounds)

- arabic_synthetic top1 2/8 is a corpus artifact: template paragraphs repeat the same 6 keywords across a topic, so pages within a topic are near-identical and page-level disambiguation is ill-posed. The generator needs per-paragraph rare words. top3 6/8 reflects the near-ties.
- faust_de produced only 1 qualifying question (short verse lines fail the 6-word filter); question sampling needs a poetry-aware path.
- Semantic engine (multilingual-e5-small) installed but benchmark not yet run.
- Noisy scans / OCR path not yet benchmarked (tesseract + ara traineddata prepared).
- Per-book query latency grows with corpus size (20ms at 1343 pages); fine for a researcher's library, revisit with indexing if a user loads hundreds of books.

Reproduce: `python scripts/benchmark.py make-corpus --out bench_output/corpus` then `python scripts/benchmark.py run --corpus bench_output/corpus --engine keyword`.
