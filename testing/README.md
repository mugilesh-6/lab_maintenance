# Testing

- Backend tests: `pytest testing/backend -v` from project root.
- Frontend tests: `cd frontend; npm test`.
- Frontend build/type check: `cd frontend; npm run build`.

PostgreSQL integration tests require a dedicated reachable PostgreSQL database configured with `TEST_DATABASE_URL` (or `DATABASE_URL`). Pure validation/unit tests run without PostgreSQL.
