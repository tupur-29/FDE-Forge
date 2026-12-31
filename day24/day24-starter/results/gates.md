# Quality gates

## Today's numbers
The current prompts produced this table:

```text
Gate                  Value  Limit   Level Result
rag_score              0.78  >= 0.75 fail  pass
rag_citation_fails        2  <= 2    fail  pass
sql_accuracy            0.8  >= 0.8  fail  pass
sql_should_refuse         0  <= 0    fail  pass
kb_coverage             1.0  >= 1.0  fail  pass
kb_relevance           0.92  >= 0.9  fail  pass
kb_stale                  1  <= 0    warn  warn
Quality gate: GREEN with 1 warning(s)
```

The output came from `python -m scripts.quality_gate`. The current RAG score was 0.78, SQL accuracy was 0.80, and knowledge-base relevance was 0.92. The closest gates to failing were `rag_citation_fails` at exactly 2 and `sql_accuracy` at exactly 0.8. `rag_citation_fails` is at its maximum allowed value, while `sql_accuracy` is at its minimum allowed value. `kb_stale` was the only warning because one stale document was waiting in `data/incoming`; the build remained green. The cost of this gate run was one local command and a few seconds of RAG, SQL, and knowledge-base measurement.

## The gate catches a bad change
I ran the old SQL prompt with:

```text
python -m scripts.quality_gate --sql-template prompts/sql_generate_v0.md
```

The old prompt table was:

```text
Gate                  Value  Limit   Level Result
rag_score              0.78  >= 0.75 fail  pass
rag_citation_fails        2  <= 2    fail  pass
sql_accuracy           0.35  >= 0.8  fail  FAIL
sql_should_refuse         3  <= 0    fail  FAIL
kb_coverage             1.0  >= 1.0  fail  pass
kb_relevance           0.92  >= 0.9  fail  pass
kb_stale                  1  <= 0    warn  warn
Quality gate: RED: 2 gate(s) failed
```

The old prompt changed SQL accuracy from 0.80 to 0.35 and changed `sql_should_refuse` from 0 to 3. The gate exited with code 1 and printed `RED: 2 gate(s) failed`. I ran the ordinary test suite with the old prompt file present; the test selection excluding the write-up check showed `5 passed`. This tells the client that tests can remain green while answer quality becomes much worse. The quality gate caught the bad change because it measured generated answers and refusal behavior, not just Python code behavior. The extra cost was one second quality-gate command and the same measured RAG/KB work, with SQL measurement replacing the current prompt.

## Why these limits
`rag_score >= 0.75` protects the client's promise that the assistant answers at least 75 of 100 golden questions correctly. The team pays the cost of maintaining a 50-question golden set, reviewing failures, and improving prompts or retrieval when the score approaches the limit.

`rag_citation_fails <= 2` protects the client from wrong citations. It allows at most 2 citation failures in 100. The team pays for citation review and prompt/retriever fixes, but the limit avoids requiring zero failures when the model can occasionally produce a malformed citation.

`sql_accuracy >= 0.8` protects the client from SQL answers that are wrong or unusable. It requires at least 80 of 100 SQL questions to be correct or correctly refused. The team pays for analyst-reviewed gold SQL, database fixtures, and prompt/model tuning.

`sql_should_refuse <= 0` protects the client from SQL being generated for requests to change data or ask for unavailable data. It requires zero such cases. The team pays for refusal examples and guard tests, but a single violation is unacceptable because it can change data or invent unsupported analysis.

`kb_coverage >= 1.0` protects every promised answer: every expected evidence pair must exist in the knowledge base. The team pays for document ingestion and evidence review, but 100 percent coverage is required before the assistant promises to answer.

`kb_relevance >= 0.9` protects the search step. Search must retrieve the evidence in the top 3 for at least 90 of 100 promised questions. The team pays for chunking, embedding, and retrieval tuning; 90 percent leaves room for edge cases without allowing search to be broadly unreliable.

`kb_stale <= 0` is a warning because a newer document waiting in incoming should be visible, but it should not automatically block release. The team pays for a human review of the newer document. The current run had one stale document, so the gate printed a warning and remained green.
