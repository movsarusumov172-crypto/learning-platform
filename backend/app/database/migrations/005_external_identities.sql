CREATE TABLE external_identities (
    provider TEXT NOT NULL CHECK(provider IN ('google', 'vk')),
    subject TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    PRIMARY KEY (provider, subject),
    UNIQUE (provider, account_id)
);

CREATE INDEX external_identities_by_account ON external_identities(account_id);
