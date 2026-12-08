# Configurator stats

Cloudflare Worker + D1 counting which configurations people take away from the web configurator
(`docs/configurator/`: file download, copied link, copied import command). Free plan.

What is stored: `schema.sql`. No address, no cookie: the IP is hashed with a secret salt and the day, only to count
the same configuration from the same address once a day for each action (file, link, command). Free text (messages, group names) is sent as `*`.

## Setup (once)

    cd stats
    npx wrangler login
    npx wrangler d1 create tr-stats           # put database_id into wrangler.toml
    npx wrangler d1 execute tr-stats --remote --file schema.sql
    openssl rand -hex 32 | npx wrangler secret put SALT
    npx wrangler deploy                       # put the printed URL into STATS_URL in docs/configurator/index.html

## Reading

    npx wrangler d1 execute tr-stats --remote --json --command "<SQL>"

    -- presets
    SELECT preset, COUNT(*) n FROM events GROUP BY preset ORDER BY n DESC;
    -- most changed settings and their values
    SELECT key, value, COUNT(*) n FROM changes GROUP BY key, value ORDER BY n DESC LIMIT 50;
    -- most common whole configurations
    SELECT config_hash, preset, n_changed, COUNT(*) n FROM events GROUP BY config_hash ORDER BY n DESC LIMIT 20;

## Report page

    stats/report.py                 # writes ~/.cache/temporalrebirth-stats/report.html and opens it
    stats/report.py out.html --no-open

Every chart and table from the queries above, one page with nothing to load. Takes about 15 s: each query is
one wrangler call.
