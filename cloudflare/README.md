# Cloudflare Pages build

The site is plain HTML at the repo root, as it was on Netlify. Cloudflare
publishes a clean copy of it, built by `build.py`:

| Cloudflare setting | Value |
|---|---|
| Framework preset | None |
| Build command | `python3 cloudflare/build.py` |
| Build output directory | `dist` |
| Environment variable | `SKIP_DEPENDENCY_INSTALL` = `1` (the site needs no npm packages) |

What `build.py` does:

- copies the public files into `dist/`, leaving out source and tooling (`src/`, `supabase/`, `*.py`, `package*.json`, `netlify.toml`, …);
- publishes `backstreet-cafe.html` as `dist/index.html`, the home page;
- adds `_redirects` and `_headers` from this folder (Cloudflare's versions of the rules in `netlify.toml`);
- builds `404.html` from the About page, so it always has the current nav and footer;
- stops the build if a key file is missing (the Search Console file, the menu, the home page's canonical link). A stopped build leaves the last good deployment live.

`netlify.toml` stays in the repo until the site has left Netlify.
