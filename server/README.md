# Authentication

The API uses MongoDB-backed email/password accounts and HTTP-only session
cookies. Passwords are stored as PBKDF2 hashes; only a hash of each random
session token is stored in MongoDB. Chat sessions are associated with their
owner, so one account cannot load or change another account's conversations.

The Docker Compose setup starts MongoDB and configures `MONGO_URI`. For local
development, start the API from the `server` directory and set `MONGO_URI` to
your MongoDB connection string.

Configuration:

- `AUTH_COOKIE_SECURE`: set to `true` when serving the API over HTTPS; leave
  false for local HTTP development.
- `CORS_ORIGINS`: comma-separated frontend origins. The default allows the
  local Vite addresses `http://localhost:5173` and
  `http://127.0.0.1:5173`, as well as Compose on port `5174`.
- `MONGO_DB_NAME`: MongoDB database name (defaults to `PDF_RAG`).

The frontend provides sign-up, sign-in, and sign-out controls. New accounts
require a valid email address and a password of at least 8 characters. The
session cookie expires after 7 days and is revoked on sign-out.

Guests can use rule-based answers without signing in. Guest conversations stay
in the browser only; AI-model answers, saved chat history, and PDF management
require an authenticated account.