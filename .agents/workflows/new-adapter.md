# /new-adapter
1. Implement the `SourceAdapter` interface from `backend/app/adapters/base.py`.
2. It must use the SAME validation and normalization pipeline as every other source.
3. Set an honest status (live / imported / simulated / unavailable / error).
4. Record last_attempt, last_success and freshness. Add tests, including a failure case.
