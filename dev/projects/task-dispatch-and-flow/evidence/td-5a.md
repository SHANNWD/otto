# TD-5a — Otto-dev adoption evidence

## Baseline identities (recorded before the first write)

- Main commit (`git rev-parse main`, equal to `HEAD` at capture): `439b9b6dc7e5420639e52f8ad28d4d4525ceba97`
- Package pin in `dev/otto.toml` `[otto]`: commit `6587318bf07f201d215f6ca859b29c3777e3d076`, tag `v0.4.0`
- Source commit (this checkout, `HEAD` at capture): `439b9b6dc7e5420639e52f8ad28d4d4525ceba97`
- Configuration identity before adoption: SHA-256 of `dev/otto.toml` =
  `b269e969d2b39c7e1e310b8f8d3fdc927372c4201c5d47dd1931c30b99a1b6cd`;
  SHA-256 of `dev/delivery.py` =
  `41c7bc1242828ada98de3c0b59d09e48b4422d340ca98ee810b0cb2cce90d343`
- Rollback commit: `439b9b6dc7e5420639e52f8ad28d4d4525ceba97`. Rollback reverts the
  nine adopted paths to this commit and discards the isolated installation below.
  No package pin is changed by this card.

## Six bound sources (each this repository's real record)

To be completed as the manifest is written; no fixture record is bound.

## Proof

To be recorded: unit command, isolated installation, and both workspace checks.
No live board post, admission, or release is performed by this card.
