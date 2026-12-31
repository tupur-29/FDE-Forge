# Day 24 stretch results

## S1: Does the gate catch real regressions?

Command:

```text
python stretch/s1_gate_regressions.py
```

Output:

```text
Change | Gate caught | Failed gates | Tests caught
RAG prompt: remove citation requirement | no | none | no
RAG prompt: answer from general knowledge when evidence is missing | yes | rag_score | no
SQL prompt: replace current prompt with Day 21 v0 prompt | yes | sql_accuracy, sql_should_refuse | no
Knowledge base: remove SOP v4.2 staff-planning evidence chunk | yes | rag_score, kb_coverage, kb_relevance | no
Knowledge base: change SOP v4.2 staff-planning section name | yes | rag_score, kb_coverage, kb_relevance | no
Knowledge base: add a newer SOP v4.4 incoming document | no | none | no
```

The ordinary test command in the script was `pytest tests/test_day24_challenge.py -k "ch2 and not gate_write_up"`. It passed for every mutation. This tells the client that ordinary tests do not catch prompt or knowledge-base regressions.

The citation-removal change was missed. The stand-in model follows the explicit phrase `"after every fact"`; removing that phrase and the output instruction did not change the current `rag_citation_fails` value, which stayed at 2. The gate limit is `<= 2`, so the change did not fail. A real model may omit citations, and a live-model prompt regression test or a citation-specific test with a real model would catch this. The current stand-in test is not enough.

The v4.4 incoming change was missed because `kb_stale` is a warning (`warn`) with limit `<= 0`. The gate printed a warning and remained green. A fail-level stale gate or a release checklist that requires a human review would catch it. The client chose warning for stale documents, so the current gate intentionally lets them through.

The RAG refusal change failed `rag_score`, the old SQL prompt failed `sql_accuracy` and `sql_should_refuse`, and the two KB corruption changes failed `rag_score`, `kb_coverage`, and `kb_relevance`. The gate caught real quality regressions that tests did not.

## S2: Ship SOP v4.3 safely

Command:

```text
python stretch/s2_sop.py
```

Output:

```text
Case | kb_coverage | kb_relevance | rag_score
v4.2 + today's golden set | {"kb_coverage": 1.0, "kb_relevance": 0.92, "rag_score": 0.78}
v4.3 + today's golden set | {"kb_coverage": 0.68, "kb_relevance": 0.66, "rag_score": 0.58}
v4.3 + proposed golden set | {"kb_coverage": 1.0, "kb_relevance": 0.95, "rag_score": 0.79}
```

The proposed golden set is `stretch/golden_set_v4.3.json`. It contains 52 questions. It changes every SOP v4.2 evidence source to v4.3, changes G18 from 400 to 300 expected customers, changes G22's threshold question from 20 to 10 euros, and adds G51 for Sunday sign-off lead time and G52 for loss-prevention notification.

The changed rules found by the v4.2/v4.3 diff are:

1. Sunday opening sign-off lead time: 10 days -> 14 days.
2. Promo-day extra cashier ratio: 1 per 400 expected customers -> 1 per 300.
3. Till difference reporting threshold: above 20 euros -> above 10 euros.
4. A difference above 100 euros also requires loss-prevention notification.

The existing golden questions whose expected answer really changes are:

- G18: 400 expected customers -> 300 expected customers.
- G51 (new): Sunday opening requires sign-off fourteen days ahead.
- G52 (new): differences above 100 euros also go to the loss-prevention team.

G22's question changes from above 20 euros to above 10 euros, but the expected answer remains `area manager`. It is a changed rule and changed question, but not a changed answer. G12 still asks who signs off Sunday opening; the answer remains `regional manager`. The 10-to-14-day rule is tested by new G51. G11-G22 source filenames change from v4.2 to v4.3, but their answers do not change except G18.

Go/no-go: do not switch with today's golden set. Coverage drops from 1.0 to 0.68, relevance from 0.92 to 0.66, and RAG score from 0.78 to 0.58. The old golden set expects v4.2 source filenames, so it treats v4.3 evidence as missing. Switch only with the proposed golden set: coverage returns to 1.0, relevance rises to 0.95, and RAG score rises to 0.79.

## S3: Make the API image smaller

Created:

```text
stretch/Dockerfile.api
stretch/requirements.api.txt
```

The API-only Dockerfile omits the dashboard/Streamlit layers, the analytical database and Text-to-SQL code, the build-time chunks/client-doc sources, and the dashboard-only dependencies. It keeps API code, RAG store, RAG evidence, sales CSVs, prompts, evaluation replay data, config, and exact API dependencies. The API smoke test needs `/health`, `/health/parts`, `/store/1/kpis`, `/ask`, `/ask` refusal, and wrong-key behavior; those paths use the kept files above, not the omitted Text-to-SQL/database or dashboard code.

Docker Desktop was unavailable, and system-wide Podman installation was blocked by sudo authentication. I used an alternate method:

1. Downloaded `python:3.12-slim` as an OCI layout with Skopeo.
2. Extracted the four OCI layers into a Python 3.12 rootfs.
3. Installed mirror-available Python 3.12 API wheels into the rootfs.
4. Copied only API-required app, source, RAG, config, prompts, eval, raw sales, docs, and vector-store files.
5. Ran the API from that rootfs under Proot.
6. Ran `python -m app.smoke` from the host against the Proot API.

Alternate API rootfs output:

```text
PASS  health     62 stores, 48,115 rows
PASS  parts      all parts ok
PASS  kpis       store 1: 4527 a day
PASS  answer     promo_rules.md > Holidays and promotions
PASS  refusal    refused
PASS  wrong key  403
Smoke test: 6 of 6 passed
```

Alternate API rootfs measurements:

```text
Disk bytes:       292,991,392
Gzip archive bytes: 103,925,450
```

The alternate API rootfs used mirror-available versions (`pandas==2.3.2`, `numpy==2.2.6`, `pydantic==2.12.5`, `fastapi==0.141.1`, `uvicorn==0.41.0`, `httpx==0.28.1`, `google-genai==1.61.0`, `anthropic==2.20.0`) because this mirror did not contain the future exact lock versions such as `pandas==3.1.2` and `numpy==2.5.5`.

For a full-vs-small comparison, I built an approximate full-current-Dockerfile rootfs from the same Python 3.12 base, the host's full Python environment (`1,583,024,542` site-package bytes), full source/data copy, Uvicorn, and Streamlit. It was:

```text
Approximate full rootfs disk bytes: 1,707,207,341
Approximate full rootfs gzip bytes: 829,775,775
```

This full rootfs is approximate because the host environment is Python 3.10 and the exact lock versions were unavailable through the mirror. It is not a Docker image inspect result. The alternate API rootfs was 82.8% smaller on disk and 87.5% smaller compressed than this approximate full rootfs, which indicates the 40% target is reachable. Docker image inspect/save numbers and a Docker-container smoke test remain blocked without Docker Desktop or a working UID-mapped container engine.
