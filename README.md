# TVGO-webOS — webOS Homebrew Repository

A self-hosted [webOS Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)
repository that mirrors the latest [markgyoni/tvgo-webos](https://github.com/markgyoni/tvgo-webos)
release, so TVGO-webOS can be installed and updated from the Homebrew Channel.

This is an unofficial mirror. The app is made by
[markgyoni](https://github.com/markgyoni/tvgo-webos) and is not affiliated with Magyar Telekom.

## Repository URL

Add this URL in **Homebrew Channel → Settings → Repositories → Add repository**:

```
https://repaa818.github.io/tvgo-webos-repo/api/apps.json
```

A root alias also exists at `https://repaa818.github.io/tvgo-webos-repo/apps.json`.

The repository is also listed as a web page at
<https://repaa818.github.io/tvgo-webos-repo/>.

## Current package

<!-- current-package:start -->
| Package | Version | File | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| `dev.markgyoni.tvgo` | `0.2.1` | [`dev.markgyoni.tvgo_0.2.1_all.ipk`](ipks/dev.markgyoni.tvgo_0.2.1_all.ipk) | 319746 bytes | `a0509fd9096be0236e3f0a852af1e126dc20120880f9eedeb58b4971b5ae1545` |
<!-- current-package:end -->

Requires webOS 6 or newer (2021 and later TVs).

## Install directly

Download the IPK from [`ipks/`](ipks/) (or from the landing page) and install it with
[webOS Dev Manager](https://github.com/webosbrew/dev-manager-desktop) or `ares-install`.
On a non-rooted TV, enable Developer Mode first as described in the
[upstream README](https://github.com/markgyoni/tvgo-webos#install).

## Files

- `api/apps.json` — Homebrew Channel repository index (canonical URL).
- `apps.json` — identical root alias.
- `api/apps/dev.markgyoni.tvgo/full_description.html` — description shown by the Homebrew Channel.
- `api/apps/dev.markgyoni.tvgo/releases/latest.json` — latest release metadata.
- `manifests/dev.markgyoni.tvgo/<version>.json` — package manifest.
- `ipks/` — hosted `.ipk` package.
- `icons/` — app icon fetched by the Homebrew Channel.
- `screenshots/` — screenshots from the upstream project's `docs/` folder.
- `source/` — unmodified upstream source archive for the hosted IPK, plus `SOURCE.txt`.
- `SHA256SUMS.txt` — checksums of the hosted IPK and source archive.

## Updates

[`.github/workflows/update.yml`](.github/workflows/update.yml) runs `scripts/update.py` daily
(and on manual dispatch). It fetches the latest upstream GitHub release, verifies the IPK
checksum against upstream's `SHA256SUMS.txt`, mirrors the IPK and matching source tarball,
extracts the icon, and regenerates the JSON files and this README's package table. You can run
the same script locally:

```sh
python3 scripts/update.py
```

## License and corresponding source

TVGO-webOS is licensed under **GPL-3.0-or-later**; see [`LICENSE`](LICENSE).
The hosted IPK is an unmodified build from the upstream
[markgyoni/tvgo-webos](https://github.com/markgyoni/tvgo-webos) release. To satisfy the GPL's
corresponding-source requirement, the unmodified source archive for the hosted release is
included in [`source/`](source/) with its checksum recorded in
[`source/SOURCE.txt`](source/SOURCE.txt) and [`SHA256SUMS.txt`](SHA256SUMS.txt).

The app includes Shaka Player (Apache-2.0), SolidJS and qrcode-generator (MIT). Screenshots in
`screenshots/` come from the upstream repository's `docs/` folder; see the
[upstream README](https://github.com/markgyoni/tvgo-webos#licence) for their attribution and
licenses.
