# PIPA evaluation data

This release preparation does not redistribute the case corpus from the internal
review snapshot. Consult the accompanying paper for collection, annotation and
privacy treatment. Confirm the dataset's redistribution terms and privacy review
separately before adding case records to a public repository.

The worked example under `regulation/` is a statute excerpt, not the case corpus.
The offline example under `examples/` is synthetic.

## Verified provenance in the source snapshot

The original private review snapshot contains `pipa_evaluation_dataset/data.jsonl`.
It contains 406 JSONL records, consistent with the PIPA benchmark size in
[Section 4 of the paper](https://arxiv.org/html/2609.19199v1#S4). Fields are
`case_id`, `case_content`, `violated_articles`, and `applied_law_year`.
This is distinct from PrivaCI-Bench, which supplies the AI Act and GDPR cases.
The record count and schema were checked; this is not a record-by-record
reconstruction of the exact evaluation inputs from published artifacts.
