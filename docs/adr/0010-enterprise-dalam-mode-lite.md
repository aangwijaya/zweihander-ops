# Metode enterprise dalam mode lite

Control plane mengikuti `BLUEPRINT-ENTERPRISE.md` dan memakai ulang kode `ops/` dari talent-scout, yang sudah dipakai untuk 94 Node. Karena Zweihander adalah proyek portofolio dengan biaya minimal (ADR 0010 di repo `zweihander`), beberapa bagian dijalankan dalam bentuk paling ringan:

- `github_identity: legacy`: token agent fine-grained yang hanya punya akses Issues, sedangkan push dilakukan dengan login `gh` Human. GitHub Apps belum dibuat.
- `secret_store: files`: secret disimpan sebagai file mode 600 di `ops/env/`, belum memakai `systemd-creds`.
- Orchestrator awalnya dijalankan dari terminal (`ops/run`). Setelah pilot Node #1 berhasil sampai merge (2026-12-04), `ops/service` dipasang sebagai service systemd user (`zweihander-ops.service`), dan Dispatch lewat label `run`.
- `automerge: [1]` dulu. Tier 2 baru ditambahkan setelah `ops/report` menunjukkan bahwa dari sepuluh Node terakhir, rata-rata intervensi kurang dari satu per Node, tidak ada merge dengan CI merah, dan tidak ada High yang lolos. Pengalaman talent-scout di Go dan Svelte belum membuktikan apa pun untuk DeepSeek di Rust.

Sandbox, Egress allowlist, Gate, Reviewer, Verifier, Audit ledger, dan Daily budget tetap dipakai penuh, karena itulah bagian yang membatasi kerusakan.

## Considered Options

- **`BLUEPRINT.md` (bentuk kecil).** Ditolak. Human harus me-merge setiap PR, padahal waktu Human adalah batas terbesar proyek ini, dan kode `ops/` yang ada sudah merupakan implementasi enterprise.
- **Enterprise penuh sejak awal.** Ditolak untuk sekarang. GitHub Apps, `systemd-creds`, dan service menambah beberapa hari setup tanpa menambah nilai untuk satu repo portofolio.

## Consequences

- Login `gh` Human yang dipakai untuk push punya akses lebih luas daripada orchestrator App. Jalur migrasi `legacy` → `apps` tetap tersedia kalau dibutuhkan.
