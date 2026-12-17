# Data

The source is the [public dataset by Ali et al.](https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies) at revision [8d07b6a42ad85939b6ae22e094c1b32058fdce55](https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies/commit/8d07b6a42ad85939b6ae22e094c1b32058fdce55). The dataset card lists GPL-3.0. Full privacy policy documents and third-party teaching or reference materials are kept out of the publication candidate.

| Original file in data/raw/ | Bytes | SHA-256 |
|---|---:|---|
| apps.csv | 410,157,567 | b84b59bd99fdcb902e0a345e29b11f2279f570e985e478b5b1da534bf1f7f0fe |
| app_genre.csv | 33,816,335 | 264777bf6d240c607a8cc77872488a7fce990b3bb2d4b9c3c698e76c0bc00d26 |
| app_store_labels.csv | 146,947,920 | f3b6ed5dba29c8f43fafa5280fba39a81e808d57ee9643d6c591f10a0b390e4a |
| app-to-policy.csv | 74,049,687 | 95624b91546f331a34d0dc0716fbc196c83e903c8bf1fad7fb2e971b53a7f1ac |

From the root, run **python src/verifica_base_privacy.py --download** to download missing originals from the pinned revision and verify all four hashes. An invalid existing file triggers an error without being replaced. Use **--input-dir** on both analysis scripts to use a different local copy. Approximately 635 MiB of download and additional space for the SQLite database and temporary files are required.

The generated data/processed/base_privacy.sqlite contains one row per app in apps, one row per app and genre in app_genres, and a target_genres lookup. The JSON in results/phase1 records source hashes and counts. The compact CSV and JSON files in results/phase2 contain the statistics used by the figures. See [methodology](../docs/methodology_phase2.md) and [streaming evidence](../docs/streaming_evidence.json).

For a staged acquisition without producing SQLite, add **--verify-only**. The acquisition pins the file paths and checks SHA-256 before promoting each download. The final replay used previously acquired originals verified against the pinned digests. The download branch was not used to retrieve the large files a second time.

See the [database schema](../docs/database_schema.md) for units, keys, relations and label states, and the [full replay recipe](../docs/reproducibility.md#full-scientific-replay) for downstream steps.
