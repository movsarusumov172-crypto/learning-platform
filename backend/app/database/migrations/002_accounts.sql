CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL UNIQUE REFERENCES guest_sessions(id),
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    verified_at INTEGER NOT NULL DEFAULT (unixepoch())
);

CREATE TABLE account_sessions (
    token_hash TEXT PRIMARY KEY NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL,
    remembered INTEGER NOT NULL CHECK (remembered IN (0, 1))
);

CREATE INDEX account_sessions_by_account ON account_sessions(account_id);
CREATE INDEX account_sessions_by_expiration ON account_sessions(expires_at);

CREATE TABLE pending_registrations (
    token_hash TEXT PRIMARY KEY NOT NULL,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    guest_id INTEGER REFERENCES guest_sessions(id),
    code_hash TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts_left INTEGER NOT NULL CHECK (attempts_left >= 0)
);

CREATE INDEX pending_registrations_by_expiration ON pending_registrations(expires_at);
CREATE INDEX pending_registrations_by_email ON pending_registrations(email_key);

CREATE TABLE password_resets (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
    nonce TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts_left INTEGER NOT NULL CHECK (attempts_left >= 0)
);

CREATE TABLE auth_rate_limits (
    bucket TEXT PRIMARY KEY NOT NULL,
    attempts INTEGER NOT NULL,
    reset_at INTEGER NOT NULL
);

CREATE INDEX auth_rate_limits_by_expiration ON auth_rate_limits(reset_at);
CREATE INDEX learning_paths_by_owner ON learning_paths(guest_id);
