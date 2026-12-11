# WORKFLOW — Zweihander

Manual operator untuk membangun Zweihander dengan metode `BLUEPRINT-ENTERPRISE.md` dalam mode lite (ADR 0010). Istilah mengikuti `GLOSSARY.md`. ADR 0002–0008 diwarisi apa adanya dari talent-scout karena kodenya juga diwarisi; ADR 0001, 0009, dan 0010 khusus untuk Zweihander. Scope produk mengikuti jalur portofolio di repo `zweihander` (ADR 0010 di sana): M1–M6 versi ramping, lalu M7.

## Status

| Fase | Status |
| --- | --- |
| Phase 0: fondasi (dokumen ini, GLOSSARY, ADR) | Selesai |
| Port `ops/` dari talent-scout dan adaptasi ke Rust | Selesai; 252 test hijau |
| Build image dan wall check | Selesai: 28/28 dinding lolos; cargo fetch lewat proxy, clippy, test, dan build musl jalan di Sandbox |
| Token agent dan Claude, supervised run pertama, pilot, Verifier | Belum |
| `automerge: [1]` | Belum |
| Pilot Node #1 | Selesai: PR #7 di-merge ke `dev` |
| Service dan label dispatch | Aktif sejak 2026-12-04 (`zweihander-ops.service`) |
| GitHub Apps, contract-sync | Tidak dikerjakan (ADR 0010) |

## Peran

| Peran | Siapa | Akses |
| --- | --- | --- |
| Human | `aangwijaya` | Semua. Me-merge Tier 3 dan Release ke `main` |
| Lead agent | Claude Code interaktif di control plane ini atau di repo `zweihander`. Menulis issue dan membaca diff PR; tidak mengulang sabotase Verifier kalau putusannya `merge` | Tool milik Human, dengan persetujuan untuk setiap aksi keluar |
| Orchestrator | `ops/service` (systemd user), yang menjalankan `ops/run` per Node (Python stdlib dan `gh`) | Login `gh` Human untuk push dan PR (`github_identity: legacy`) |
| Worker | Ditentukan label Node: `agent:opencode` (default, `opencode-go/deepseek-v4-pro`) atau `agent:claude` (`claude-opus-5-5`) | Hanya Sandbox, dengan token yang hanya punya akses Issues |
| Reviewer | Coding Agent yang **tidak** menulis Node itu, read-only | Sandbox. Semua yang ditulisnya dibuang |
| Verifier | Sama dengan Reviewer, di clone tersendiri | Sandbox. Semua yang diubahnya dibuang |

**Memilih label `agent:`.** Pakai `agent:opencode` untuk hampir semua Node: kesalahan Worker tertangkap compiler, `clippy`, test, dan Gate, lalu diulang dengan biaya murah, sedangkan Opus sebagai Reviewer dan Verifier menangkap yang tidak terlihat oleh alat itu. Pakai `agent:claude` hanya untuk Node yang menyentuh kode keamanan diri Zweihander atau format data (Tier 3: `safe_read`, Fingerprint, format Report, path sudo). Untuk Node seperti itu, DeepSeek yang me-review, lalu Human me-merge setelah Lead agent memeriksanya dengan `pr-verifier`. `lib.reviewer_of` dan Policy test memastikan tidak ada Coding Agent yang menilai Node-nya sendiri.

Lead agent, Worker Claude, serta Reviewer dan Verifier Claude memakai kuota Claude yang sama. Kalau kuota habis, Orchestrator melakukan Pause pada Claude saja. Node `agent:opencode` tetap dikerjakan, tetapi menunggu review.

## Repo

| Repo | Isi | Branch |
| --- | --- | --- |
| `aangwijaya/zweihander-ops` (repo ini) | Orchestrator, prompt, konfigurasi, dan dokumen workflow | `dev` → `main` lewat PR |
| `aangwijaya/zweihander` | Produk. Di-checkout ke `zweihander/` (di-gitignore) | Integration branch `dev`, Release ke `main` |

`~/projects/zweihander` tetap menjadi checkout Human dan Lead agent untuk pekerjaan SPEC. Orchestrator hanya memakai `zweihander/` di sini beserta worktree di `wt/`.

## Konfigurasi

Semua nilai ada di `ops/tiers.yaml`, satu-satunya file konfigurasi. Ringkasannya:

```yaml
integration_branch: dev
automerge: [1]                 # Tier 2 setelah target terpenuhi (ADR 0010)
opencode_model: opencode-go/deepseek-v4-pro   # dicek dengan `opencode models opencode-go`
opencode_effort: high
claude_model: claude-opus-5-5  # Worker untuk agent:claude, Reviewer dan Verifier untuk agent:opencode
claude_effort: medium
budget_usd: 6
daily_budget_usd: 20
budget_tz: Asia/Jakarta
max_attempts: 3
github_identity: legacy
secret_store: files
human_login: aangwijaya
```

**Perintah green** (sama dengan aturan milestone di `CLAUDE.md` repo `zweihander`):

```bash
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
```

**Egress allowlist:** `api.anthropic.com`, `opencode.ai`, `models.opencode.ai`, `api.github.com`, `github.com`, `index.crates.io`, `static.crates.io`. Worker tidak diberi akses ke situs dokumentasi. Fakta yang harus diverifikasi ke sumber resmi (key config Coding Agent, nama class framework LLM App) dikerjakan Lead agent sebagai Node Tier 3, lalu dipakai Worker sebagai data.

**Tier** untuk repo `zweihander` (`ops/tiers.yaml`, dijaga Policy test):

- Tier 3:
  - aturan Coding Agent: `CLAUDE.md`, `AGENTS.md`, `.claude/*`, `.agents/*`, `.opencode/*`, `opencode.json`, `skills/*`, `skills-lock.json`;
  - `.github/*`;
  - dokumen sumber kebenaran: `docs/SPEC.md`, `docs/adr/*`, `GLOSSARY.md`;
  - dependency: `Cargo.toml` dan `crates/*/Cargo.toml`;
  - format Report dan Fingerprint: `crates/zwei-core/src/lib.rs` dan `crates/zwei-core/src/fingerprint.rs`;
  - keamanan diri Zweihander: `crates/zwei-core/src/safe_read.rs`, `crates/zwei-tui/src/host.rs`;
  - data dan atribusi terverifikasi: `crates/zwei-coding-agent/rules/coding-agents.toml`, `crates/zwei-code/rules/NOTICE-gitleaks`;
  - `LICENSE-*`.
- Tier 1: `*.md`, `docs/*`, `crates/*/tests/*`.
- Selalu diizinkan di luar Fence: `Cargo.lock`, `docs/LESSONS.md`. Perubahan yang hanya menyentuh `Cargo.lock` atau `.gitignore` tidak butuh pembuktian red.

## Perbedaan dari talent-scout

- **Satu repo app** (`lib.REPOS`). Worker dipilih per Node lewat label `agent:`. Reviewer dan Verifier selalu Coding Agent yang lain (`lib.reviewer_of`). Di talent-scout, Reviewer dipilih per repo dan Verifier selalu Claude; itu akan membuat Node `agent:claude` dinilai oleh Claude sendiri. Kode `ops/` tetap mendukung banyak repo, dan test-nya memakai dua repo palsu (`client`, `server`) supaya jalur itu tetap teruji.
- **Gate untuk Rust.** Bukti sebuah Node adalah integration test di `crates/<crate>/tests/*.rs` beserta fixture di `crates/<crate>/tests/fixtures/`. Keduanya diletakkan di atas commit base dan harus gagal di sana. Unit test di dalam `src/` boleh, tetapi tidak dihitung sebagai bukti, karena tidak bisa dipisahkan dari kodenya.
- **Secret di fixture.** Zweihander adalah pemindai secret, jadi fixture-nya memang berisi nilai berbentuk secret. Gate hanya menerimanya di `crates/*/tests/fixtures/` dan kalau nilainya ditandai palsu (`EXAMPLE`, `FAKE`, `DUMMY`). Di luar fixture, tanda itu tidak berlaku.
- **Sandbox Rust.** Image `zweihander` memakai Rust 1.98.1 (sama dengan host) plus `rustfmt`, `clippy`, target musl, dan `gcc`. `CARGO_HOME` per run ada di `/tmp`. `~/.cargo` milik host tidak pernah di-mount karena menyimpan token crates.io. `target/` tetap di worktree (disk), bukan di tmpfs.
- **Warm cache:** `ops/sandbox warm` mengisi `CARGO_HOME` dan `target/` dari `main` (ADR 0005). Sebelum Release pertama, `main` belum punya `Cargo.toml`, jadi setiap run masih mengunduh dan meng-compile dari nol.
- **Nama:** image `zweihander-*`, network `zw-sandbox`, proxy `zw-egress`, container `zw-*`, ledger `~/.local/state/zweihander-ops`. Kedua control plane bisa jalan di mesin yang sama.
- **Dibuang:** `contract-sync`, `.env` untuk agent, dan pengecekan live gate atau migrasi di Release. Diganti dengan pengingat Release untuk perubahan Host Scanner dan format Report atau Fingerprint.

## Yang belum selesai

1. ~~Build image dan wall check.~~ Sudah: `zweihander-zweihander` (3,05 GB) dan `zweihander-egress`. Semuanya, termasuk disk WSL, ada di drive D.
2. ~~Di repo `zweihander`: aturan integration test, `.gitignore`, `AGENTS.md`.~~ Sudah (`4a9d49c`). Aturan sekarang ada di `AGENTS.md`, dan `CLAUDE.md` hanya berisi `@AGENTS.md`.
3. **Supervised run pertama** pada satu Node M1 yang kecil, lalu pilot.

## Menjalankan Node

- **Normal:** tambahkan label `run` ke issue Node, dari laptop atau aplikasi GitHub di HP. Setiap 90 detik, `zweihander-ops.service` membaca GitHub, membersihkan Node yang sudah di-merge, mencoba ulang sekali Node yang terputus, lalu memulai Node siap pertama yang berlabel `run` dari akun `aangwijaya`. Label dari akun lain dicabut. Satu Node per repo.
- **Merge:** setelah Node siap, merge PR-nya saja dan biarkan label `run` tidak terpasang. Menambahkan `run` lagi ke Node yang siap berarti PR-nya dikirim balik untuk dikerjakan ulang.
- **Perbaikan kecil:** putusan Verifier `fix-small` atau `rework` dikembalikan ke Worker satu kali (`fix_small_rounds`), lalu Verifier memeriksa ulang. Kalau putusannya masih bukan `merge`, PR diserahkan ke Human. Review kedua hanya untuk Tier 3.
- **Manual:** `ops/auto zweihander#N` menjalankan satu Node di tmux tanpa konfirmasi. `ops/run --node zweihander#N` (supervised) meminta `y` untuk setiap langkah keluar. Selama salah satunya memegang repo, service tidak menyentuh repo itu.
- **Berhenti:** `ops/stop` menahan Node baru, `ops/stop --now` juga menghentikan yang sedang jalan, dan `ops/stop --resume` membukanya lagi.
- **Memantau:** `systemctl --user status zweihander-ops`, `journalctl --user -u zweihander-ops -f`, dan `ops/.state/service-zweihander.log`.
- Service talent-scout dan Zweihander memakai kuota Claude dan OpenCode Go yang sama, tetapi Daily budget-nya dihitung terpisah.

## Release

Release adalah satu-satunya jalan ke `main` (ADR 0008):
1. Lead agent memperbarui `CHANGELOG.md` di `dev`. Judul `## Unreleased` diganti dengan versi, tanggal (YYYY-MM-DD) ditulis di baris berikutnya, lalu poin singkat satu baris per fitur atau fix.
2. Jalankan `ops/release zweihander` untuk memeriksa syaratnya: CI `dev` hijau, ada PR yang belum dirilis, dan CHANGELOG punya versi baru bertanggal di paling atas. Setelah itu, `ops/release zweihander --open` membuka PR Release.
3. Human me-merge PR itu.

## Setup yang hanya bisa dilakukan Human

1. ~~Buat repo GitHub `aangwijaya/zweihander-ops`, lalu push repo ini.~~ Sudah.
2. ~~Clone repo app ke dalam control plane.~~ Sudah. `~/projects/zweihander` dan `zweihander-ops/zweihander` adalah dua checkout dari repo yang sama. Edit di salah satu saja, lalu push/pull, supaya tidak tertukar.
3. Di `aangwijaya/zweihander`, jadikan `dev` sebagai default branch. Buat ruleset `prod` untuk `main` (PR dengan 1 approval dan check wajib) dan `integration` untuk `dev` (check wajib, tanpa force push).
4. Token agent fine-grained untuk `aangwijaya/zweihander` saja, dengan akses Issues read/write dan Metadata read. Simpan tanpa echo: `mkdir -p ops/env && read -rs T && printf '%s' "$T" > ops/env/agent.gh-token && chmod 600 ops/env/agent.gh-token && unset T`.
5. Token Claude dari `claude setup-token`, disimpan dengan cara yang sama.
6. Pastikan OpenCode Go punya batas pengeluaran dan tidak ada top-up otomatis.
7. Podman rootless sudah terpasang (5.7.0). Jalankan `ops/sandbox build`, lalu `ops/run --check-sandbox`.
