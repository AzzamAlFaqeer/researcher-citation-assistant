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

## Round 3 (partial): semantic engine e5-small, candide_fr + arabic_synthetic only

```
build 28.5s for 143 pages (vs 0.6s lexical), peak_mem_mb 1607 (torch + model)
top1_rate 0.214   top3_rate 0.571   junk_rejected 0/3
```

Findings:
- BM25 beats e5-small on verbatim keyword questions (semantic similarity smears across near-identical pages). The semantic engine should win on paraphrased questions; that question type is not in the benchmark yet.
- Absolute cosine thresholds cannot reject junk for e5: out-of-distribution questions still score ~0.8. Junk rejection needs a lexical gate.
- e5-small + torch costs ~1.6GB peak RAM and ~40x slower indexing on CPU.

Planned fix (batch 3): hybrid retrieval: BM25 whole-word gate + BM25 candidates, semantic re-rank of the top N; paraphrase-question benchmark set; lazy-load the model only when the user opts into semantic mode.

## Round 4 (batch 3), lexical engine, all literal

- Arabic generator now adds rare words plus a unique marker word per paragraph (116 pages); all 3000 markers survive the PDF extraction round trip.
- Question builder now keys on lowest-document-frequency words (boilerplate-only lines are not valid questions). Full run, 6 books, 42 questions: top1 1.0, top3 1.0, junk rejected 3/3, build 5.8s, peak 231MB. Earlier rounds used easier-to-confuse questions, so do not compare the 1.0 directly with 0.73 in round 2.
- Paraphrase questions (7 handcrafted, no shared keywords, EN books only): keyword engine top1 1/7, top3 3/7. Hybrid (BM25 gate + e5 rerank of 20 candidates): top1 2/7, top3 3/7, ~4.1s per query, peak 1443MB. Sample is too small to claim a gain; the cost is large.
- OCR scans: first run scored 0/16. Cause 1: this box has no English tesseract data (eng.traineddata symlink pointed nowhere), so English pages were read with the Arabic model (garbage). Cause 2: the old default forced "ara+eng". Fix applied: ocr_lang="auto" scores each installed language on the first scanned page. NOT re-benchmarked and the auto picker is NOT unit tested. The synthetic Arabic scans also look reversed in OCR output (rendering artifact of the generator), so that number is unreliable.
- Bug fixed in the benchmark: scan questions were sampled from the whole source book instead of the scan's page window.

## Round 5 (batch 4), OCR scans with working language data, all literal

- scan_en_noisy (30 noisy rotated pages, tesseract eng): top1 8/8, top3 8/8, junk rejected 3/3, build 233.7s (about 7.8s/page OCR), peak 311MB.
- scan_ar_noisy (12 noisy pages): the old generator rendered unshaped reversed Arabic, which tesseract could never read. New generator renders the scan source with insert_htmlbox + Amiri (properly shaped pixels; its text layer does not round-trip, but a scan only needs pixels). Result: top1 5/8, top3 7/8, junk 3/3, build 138.4s, peak 256MB. Remaining misses are OCR word noise vs the whole-word gate, not a pipeline bug.
- OCR language: default is now auto (pick_language scores each installed language on the first scanned page). Root cause of the round-4 zero: the box's eng.traineddata symlink pointed nowhere, so English pages were read as Arabic. Unit tests added: pick_language on an English page, and auto OCR end-to-end on an image-only PDF (both skip when tesseract is absent).
- CI: the "1 skipped" test was the OCR test; pytesseract/Pillow were missing from requirements-dev.txt. Added.

## Round 6 (batch 5), all literal

- Fuzzy OCR-error tolerance in the lexical engine: query words absent from the vocabulary are retried against vocabulary words within one edit (weight 0.6, up to 3 variants, words of 5+ letters only). Junk rejection keeps an exact-or-two-fuzzy-hits gate. Unit tests: tolerance, refusal when all words corrupted, junk still refused, exact-path scores bit-identical with fuzzy on/off.
- Paraphrase set expanded to 15 questions (added candide_fr x3, faust_de x3; whitespace-normalized anchor matching). Keyword: top1 3/15 (0.2), top3 7/15 (0.467). Hybrid (BM25 + e5 rerank): top1 7/15 (0.467), top3 9/15 (0.6), about 4.2s per query, peak 1493MB. First evidence the semantic rerank earns its cost on paraphrase questions; still a small sample.
- faust_de question sampling fixed for poetry (adjacent lines joined into units): now 8 questions per run (was 1-2).
- Full lexical run after all changes (6 books, 48 questions): top1 1.0, top3 1.0, junk 3/3, build 5.9s, peak 240MB. Exact path unchanged by fuzzy.
- Scans with fuzzy on: scan_en_noisy top1 8/8 top3 8/8 (build 243.2s); scan_ar_noisy top1 6/8 top3 8/8 (build 135.0s), junk 3/3, peak 354MB. Fuzzy lifted scan_ar from top1 5/8 / top3 7/8.

## Round 7 (batch 6), hybrid on plain questions, all literal

- Hybrid with pure e5 re-sort on the 48 plain keyword questions: top1 0.271, top3 0.542, junk 3/3, peak 1567MB. Far worse than lexical alone (1.0).
- Hybrid with reciprocal-rank fusion (BM25 + e5): top1 0.604 (P&P 5/8, Moby 5/8, Tale 4/8, Candide 7/8, Faust 3/8, Arabic 5/8). Still below lexical 1.0.
- Fix applied: rerank only when the BM25 leader is not clearly ahead (leader < 1.5x runner-up). Unit-tested with a recording reranker. NOT yet benchmarked: the plain and paraphrase hybrid runs with this gate did not finish in this session.
- Real Arabic book added to the corpus definition (Ibn Khaldun, Prolegomenes, 1858, archive.org OCR text, text downloaded locally). NOT yet rendered or benchmarked.

## Known gaps (next rounds)

- arabic_synthetic top1 2/8 is a corpus artifact: template paragraphs repeat the same 6 keywords across a topic, so pages within a topic are near-identical and page-level disambiguation is ill-posed. The generator needs per-paragraph rare words. top3 6/8 reflects the near-ties.
- faust_de poetry sampling fixed in batch 5 (joined line units): 8 questions.
- Semantic engine (multilingual-e5-small) benchmarked partially (round 3 above); full-corpus run pending the hybrid reranker.
- Fuzzy OCR mode done (round 6). scan_ar top1 6/8 top3 8/8; remaining misses are words corrupted by more than one character.
- Per-book query latency grows with corpus size (20ms at 1343 pages); fine for a researcher's library, revisit with indexing if a user loads hundreds of books.

Reproduce: `python scripts/benchmark.py make-corpus --out bench_output/corpus` then `python scripts/benchmark.py run --corpus bench_output/corpus --engine keyword`.

## Round 8 (batch 8), all literal

- Changes under test: dedup of identical passages, tail cut after a sharp score fall (rel_drop 0.5), rarity-weighted extractive explanation, real Arabic book (Ibn Khaldun, 169 pages, OCR text of an 1858 scan) added to the corpus.
- Lexical, non-scan docs (7 docs, 56 questions): top1 8/8 and top3 8/8 on every doc including muqaddima_ar; junk 3/3.
- Scans must be benchmarked on their own (`--only scan_en_noisy`): in a combined run the scan competes with its own source book in one index (same text, different page numbers), which scored scan_ar_noisy 0/8. That was a benchmark artifact, not an engine regression. Separate runs: scan_en_noisy top1 8/8 top3 8/8 (build 253.9s, peak 309.9MB); scan_ar_noisy top1 5/8 top3 8/8 (build 151.3s, peak 254.9MB); junk 3/3 both. (Batch 5 run had scan_ar top1 6/8; one question moved, OCR run-to-run noise or the dedup/tail cut, not isolated.)
- Gated hybrid (BM25 + e5 RRF, rerank only if leader < 1.5x runner-up), plain questions, 7 non-scan docs: top1 0.804 overall (P&P 6/8, Moby 7/8, Tale 7/8, Candide 8/8, Faust 4/8, arabic_synthetic 5/8, muqaddima 8/8), top3 mostly 7/8, junk 3/3, about 0.5 to 4.2 s per query, peak 1387MB. Still below lexical (all 8/8): the gate reduces the hybrid damage but does not remove it, so hybrid stays opt-in.
- Paraphrase set now 20 questions (5 Arabic added on arabic_synthetic; muqaddima has none). Keyword: top1 3/20 (0.15), top3 7/20 (0.35). Hybrid: top1 4/20 (0.2), top3 8/20 (0.4). On the 15 English/FR/DE questions: keyword top1 2/15 top3 7/15, hybrid top1 4/15 top3 8/15. The batch-6 figure (hybrid 7/15) came from the ungated version; the gate gives up most of that gain. Arabic paraphrase: 0/5 for both engines (synthetic template book, so few semantic cues).

## Round 9 (batch 9)

- Arabic matching normalization (diacritics, tatweel, alef variants, alef maqsura). Found by inspection: Python's `\w` does not match Arabic diacritics, so a vowelled word like الْعِلْمُ was tokenized into single letters (`['ال','ع','ل','م']`) and could never match an unvowelled query. Quotes keep the original text.
- Regression run, lexical, 7 non-scan docs, 56 questions: top1 1.0, top3 1.0, junk 3/3 (same as before). The corpora have no diacritics, so this benchmark does not measure the gain; it is covered by unit tests (71 pass).

## Round 10 (batch 12): a real scan, all literal

Input: archive.org item AAlexandrina-028220, Ibn Khaldun, Prolegomenes (de Slane, Paris 1858), public domain, image-only scan of 421 pages. The engine OCRs 25 scan pages itself (tesseract ara). Gold comes from archive.org's own OCR text layer (a different OCR engine, page-aligned, stored in visual order, so each word is reversed back). A question is the rarest words of a page in that layer; a hit means our OCR of the scan retrieves that page. Script: `scripts/real_scan_check.py`.

- Sample A (pages 41, 45, ... 137; 5-word questions): 25 pages OCR'd in 102.8s on 2 shared CPUs, 25 questions, top1 25/25, top3 25/25, 0 refused.
- Sample B (pages 201, 208, ... 369; 3-word questions): build 105.5s, top1 20/25, top3 20/25, 5 refused. The 5 refused questions are built from rare words that are themselves reference-OCR garbage (for example a token like ويظهرعليما), so no engine could match them; every question that was answered was answered correctly (20/20).
- Finding that came from the real input: the reference OCR (and real printed Arabic OCR in general) uses Persian letter forms (ی ک ھ ہ). normalize_text now folds them to ي ك ه, so a normal keyboard query matches. Unit tested.
- Caveats: gold and engine are both OCR, so this measures retrieval robustness to real OCR noise, not text accuracy; one book, one print style (1858 Paris edition); words chosen as df==1 inside a 25-page sample, which is easier than a 421-page library.

## Round 11: whole-book run exposes OCR language bug (real scan, Ibn Khaldun Prolegomena, archive.org AAlexandrina-028220)

Whole 421-page run, language auto-detected from page 0 (Latin cover): `{"pages": 421, "ocr_pages": 412, "build_s": 2790.2, "questions": 78, "top1": 0, "top3": 0, "refused": 78}`.
Cause: every page was OCR'd as English. Fix: language is chosen from 5 pages spread through the book (`ocr.pick_language_multi`). Regression test added.

Re-run after the fix, first 20 pages including the cover (`--start 0 --step 1 --pages 20 --words 4`):
`{"pages": 20, "ocr_pages": 15, "build_s": 1538.9, "questions": 11, "top1": 10, "top3": 11, "refused": 0}`
Not re-run: the full 421 pages (about 47 min uncontended). Build time here was slow because the box was shared.

## Round 12: full 421-page real scan after the OCR language fix

`{"pages": 421, "ocr_pages": 412, "build_s": 5362.4, "questions": 76, "top1": 72, "top3": 73, "refused": 3}` (rarest-word questions, `--words 4`, `--sample 78`).
Before the fix the same run was 0/78 (Round 11).

Natural Arabic questions (6, plain keyword mode, gold page vs returned pages):
- 46: [46, 47, 131] hit top1
- 61: [60, 61, 59] hit top3 (not top1)
- 91: [260, 121, 19] miss
- 120: [120, 50, 212] hit top1
- 300: [384, 300, 391] hit top3 (not top1)
- 380: [380, 382, 379] hit top1
Result: top1 3/6, top3 5/6. Only 6 questions, so this is a smoke check, not a benchmark. Misses are paraphrase-style questions with few exact words in common with the OCR text, where semantic mode (opt-in) is the intended tool.

## Round 13: semantic reranker (e5-small, gated hybrid) on the real scan

Same 6 natural Arabic questions, same corrected 421-page index.
- keyword only: top1 3/6, top3 5/6
- gated hybrid (rerank_ratio 1.5, the shipped opt-in setting): top1 4/6, top3 6/6
- always rerank (rerank_ratio 100): top1 4/6, top3 6/6
Page 91 moved from a miss to rank 2 and page 300 from rank 2 to rank 1. Page 120 and 380 kept rank 1/1; nothing got worse at top1.
Caveats: 6 questions is too few to prove a gain. Cost: about 1.5GB RAM peak and several seconds per question on this 2GB box (two processes at once got OOM-killed).
Decision: keep semantic opt-in (RCA_RERANK=1). Not default: gain unproven at n=6, RAM cost excludes small phones/servers, and Round 6 showed ungated reranking hurts verbatim queries.
