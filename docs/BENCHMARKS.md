# Reproducible context retrieval checks

Run with Python 3.10+ from the checkout:

```sh
python -m sense_core.cli benchmark
python scripts/benchmark_repository.py
```

The synthetic fixture uses ten deterministic text documents with four distinctive markers placed late in separate files. The real-source fixture uses six explicit SENSE Python source files and six labeled unique-symbol queries. Baseline: concatenate the complete selected corpus independently for each query. Candidate: deterministic lexical selection with the displayed character budget.

| Fixture | Expected markers retrieved | Candidate budget per query | Baseline characters | Selected characters |
| --- | ---: | ---: | ---: | ---: |
| synthetic-v1 | 4/4 | 512 | 370,660 | 2,048 |
| sense-source-v1 | 6/6 | 800 | 164,418 | 4,758 |

Recorded on Python 3.12 with the 0.1 candidate. Real-source character counts vary as the implementation changes. This is a deliberately small sanity check of retrieval and bounded payload size, not a representative AI coding benchmark. Unique symbol matches are easy; ambiguous, multi-file and semantic queries can fail. The full-corpus baseline is intentionally naive, not a competing tool. Character counts exclude file names, JSON overhead, instructions and tokenizer behavior. No LLM is called; no actual token consumption, latency, cost, model accuracy, or productivity is measured. No claim of superiority over other projects is supported.

Next step: matched tasks across real projects with permission, model/provider versions, actual usage, answer correctness, latency and regression evidence. Report negative results too.
