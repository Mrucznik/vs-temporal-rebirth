-- One row per configuration taken away from the web configurator (file, link or command).
-- The same configuration from the same address counts once a day for each action (file, link, command): ip_hash is
-- salted with the day, so it cannot be reversed nor followed from one day to the next.
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  day TEXT NOT NULL,            -- YYYY-MM-DD, UTC
  ts INTEGER NOT NULL,          -- unix seconds
  ip_hash TEXT NOT NULL,
  config_hash TEXT NOT NULL,    -- preset + changed keys; equal hashes = equal configurations
  schema_v INTEGER,
  preset TEXT NOT NULL,         -- preset the user started from
  nearest TEXT,                 -- preset closest to the result
  lang TEXT,
  action TEXT NOT NULL,         -- file | link | command
  n_changed INTEGER NOT NULL,
  country TEXT,                 -- from Cloudflare, two letters
  UNIQUE (day, ip_hash, config_hash, action)
);
-- What differs from the preset. Free text arrives as "*".
CREATE TABLE IF NOT EXISTS changes (
  event_id INTEGER NOT NULL REFERENCES events(id),
  key TEXT NOT NULL,
  value TEXT NOT NULL           -- JSON of the value
);
CREATE INDEX IF NOT EXISTS changes_key ON changes (key, value);
CREATE INDEX IF NOT EXISTS events_day ON events (day);
