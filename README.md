# agent-sandbox

An LLM writes Python, it runs in an isolated Docker container against your tests,
and failures are fed back until it passes or runs out of attempts.

## Run
    pip install -r requirements.txt
    docker pull python:3.12-slim
    export LLM_BASE_URL=... LLM_API_KEY=... LLM_MODEL=...   # any OpenAI-compatible API
    uvicorn app.main:app

    curl -X POST localhost:8000/jobs -H 'content-type: application/json' \
      -d '{"task":"Write add(a, b)","tests":"assert add(2, 3) == 5"}'
    curl localhost:8000/jobs/<id>

    python -m pytest -v

## Known limits (do not expose this to the internet)
- No authentication or rate limiting.
- Jobs are in memory and lost on restart.
- Containers share the host kernel; stronger isolation would use gVisor or microVMs.
- Generated code runs in the same process as the tests, so hostile code can still tamper with them.

## Next steps
1. Token-bucket rate limiter on POST /jobs.
2. Redis queue with separate workers, retries and crash recovery.
3. Store jobs in PostgreSQL.
4. Benchmark: how many tasks are solved on attempt 1 versus attempt 3.
