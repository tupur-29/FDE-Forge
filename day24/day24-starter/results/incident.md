# Incident: red build after the night merge

## What broke
| Fault | Symptom the client saw | Cause and file | How I found it | Fix |
| --- | --- | --- | --- | --- |
| 1 | CI build was red, and one run built an image even though tests had failed | The merge removed `needs: test` from `.github/workflows/ci.yml`, so build ran independently of test and could be red or build from a change whose tests failed. | Read the merge commit and `scripts/check_night.py`, then inspected the workflow's `build.needs`. | Restored `needs: test` so build starts only after test passes. Cost: one YAML line, no runtime cost. |
| 2 | Dashboard showed `API: not running`, while Docker reported the API healthy | The dashboard URL changed to `http://localhost:8000` in `docker-compose.yml`; inside the dashboard container localhost meant the dashboard container, not the API container. | Compared the merge diff with the Compose dashboard environment, then ran the own check against the broken copy. | Restored `STORE_API_URL=http://api:8000`, the Compose service DNS name. Cost: one YAML value, no runtime cost. |
| 3 | API container did not listen on the network interface Docker expected | The Dockerfile default command changed `0.0.0.0` to `127.0.0.1`; the API then listened only inside the API container. | Inspected the merge diff and Dockerfile `CMD`, then checked the broken copy with the own check. | Restored `--host 0.0.0.0`. Cost: one Dockerfile argument, no runtime cost. |
| 4 | Security scan found API keys in yesterday's image | The merge removed `.env` from `.dockerignore`, allowing Docker build context to include the local `.env` file. | Inspected `.dockerignore` after the merge and checked `scripts/check_night.py`'s ignore fault. | Restored `.env` in `.dockerignore`; `.env` is also loaded through Compose `env_file`, so secrets remain runtime-only. Cost: one ignore line, negligible build-context cost. |
| 5 | SQL guard accepted dangerous attach/detach statements | The merge removed `ATTACH` and `DETACH` from `t2s/guard.py`'s forbidden set. | Read the merge diff and ran `scripts/check_night.py`; the guard fault was one of five. | Restored both names to `FORBIDDEN`. Cost: two forbidden tokens, negligible validation cost. |

## Why CI did not catch all of it
The acceptance tests and CI checker only checked the shape of the workflow and Docker files. `scripts/check_ci.py` checked that `needs: test` existed, but the merge removed it and the checker was not run after the merge. The Docker checker checked common rules, but it did not prove that the API and dashboard could reach each other. It also did not run the containers or smoke test. The security scan found `.env` in an image, but CI did not run that scan. The test workflow ran tests, but test success did not gate build because `needs: test` was removed. In the broken workflow, build could run independently, so a failed test did not stop the image build. The merge script's harmless tidy edits also made the diff large, which made it easier to miss the five actual faults.

Evidence from local output:

```text
Night-merge faults fixed: 0 of 5
```

Before the fixes, `scripts.check_night` reported zero fixed. After the fixes it reported:

```text
Night-merge faults fixed: 5 of 5
```

The Docker and CI checkers were still clean after the merge because they did not test actual container reachability or run the security scan. The Challenge 1 acceptance run before the fixes selected four tests; the own-check test was one of those and failed on the broken copy. After the fixes:

```text
4 passed, 6 deselected
```

## What we changed so it cannot happen again
The own check in `tests/test_day24_own.py` has two tests. `test_api_listens_on_all_container_interfaces` reads the Dockerfile and asserts that the API command contains `--host` and `"0.0.0.0"`, and does not contain `"127.0.0.1"`. `test_dashboard_uses_api_service_dns` reads Compose YAML and asserts that dashboard `STORE_API_URL` is `http://api:8000`. This directly tests the container networking contract that the generic Docker checker missed.

I made a temporary copy of the repository, changed the Dockerfile from `0.0.0.0` to `127.0.0.1`, and changed Compose from `http://api:8000` to `http://localhost:8000`. Running the own check on that broken copy produced:

```text
FF                                                                       [100%]
=================================== FAILURES ===================================
_________________ test_api_listens_on_all_container_interfaces _________________
E   assert '"0.0.0.0"' in dockerfile
_____________________ test_dashboard_uses_api_service_dns ______________________
E   assert environment["STORE_API_URL"].rstrip("/") == "http://api:8000"
E   AssertionError: assert 'http://localhost:8000' == 'http://api:8000'
=========================== short test summary info ============================
FAILED tests/test_day24_own.py::test_api_listens_on_all_container_interfaces
FAILED tests/test_day24_own.py::test_dashboard_uses_api_service_dns
2 failed in 0.45s
```

I then ran the same check on the fixed files:

```text
..                                                                       [100%]
2 passed in 0.14s
```

The fix cost is two test functions and four assertions in one test file. The check adds about 0.14 seconds to a local run and does not add a Docker build or network call. The CI workflow now restores `needs: test`, so build cannot start until test succeeds. The `.env` ignore and SQL guard were restored, and the API host was restored.
