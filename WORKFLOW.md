# WORKFLOW — Zweihander

Manual operator untuk membangun Zweihander dengan metode `BLUEPRINT-ENTERPRISE.md` dalam mode lite (ADR 0003). Istilah mengikuti `GLOSSARY.md`. Scope produk mengikuti jalur portofolio di repo `zweihander` (ADR 0010 di sana): M1–M6 versi ramping, lalu M7.

## Status

| Fase | Status |
| --- | --- |
| Phase 0: fondasi (dokumen ini, GLOSSARY, ADR) | Menunggu konfirmasi Human: peran, repo, `human_login` |
| Port `ops/` dari talent-scout dan adaptasi ke Rust | Belum |
| Gate, supervised run pertama, pilot Sandbox, Verifier | Belum |
| `automerge: [1]` | Belum |
| Service dan label dispatch, GitHub Apps, contract-sync | Tidak dikerjakan (ADR 0003) |

## Peran

| Peran | Siapa | Akses |
| --- | --- | --- |
| Human | `aangwijaya` | Semua. Me-merge Tier 3 dan Release ke `main` |
| Lead agent | Claude Code interaktif di control plane ini atau di repo `zweihander` | Tool milik Human, dengan persetujuan untuk setiap aksi keluar |
| Orchestrator | `ops/run` (Python stdlib dan `gh`) | Login `gh` Human untuk push dan PR (`github_identity: legacy`) |
| Worker | OpenCode, `opencode-go/deepseek-v4-pro` | Hanya Sandbox, dengan token yang hanya punya akses Issues |
| Reviewer | Claude Code, `claude-opus-5-5`, read-only | Sandbox. Semua yang ditulisnya dibuang |
| Verifier | Claude Code, `claude-opus-5-5`, di clone tersendiri | Sandbox. Semua yang diubahnya dibuang |

Reviewer, Verifier, dan Lead agent memakai kuota Claude yang sama. Kalau kuota habis, Orchestrator melakukan Pause pada Claude saja. Worker tetap bisa jalan, tetapi Node-nya menunggu review.

## Repo

| Repo | Isi | Branch |
| --- | --- | --- |
| `aangwijaya/zweihander-ops` (repo ini) | Orchestrator, prompt, konfigurasi, dan dokumen workflow | `dev` → `main` lewat PR |
| `aangwijaya/zweihander` | Produk. Di-checkout ke `zweihander/` (di-gitignore) | Integration branch `dev`, Release ke `main` |

`~/projects/zweihander` tetap menjadi checkout Human dan Lead agent untuk pekerjaan SPEC. Orchestrator hanya memakai `zweihander/` di sini beserta worktree di `wt/`.

## Konfigurasi yang sudah diputuskan

Nilai ini akan masuk ke `ops/tiers.yaml` saat `ops/` di-port.

```yaml
integration_branch: dev
automerge: [1]                 # Tier 2 setelah target terpenuhi (ADR 0003)
opencode_model: opencode-go/deepseek-v4-pro   # dicek dengan `opencode models opencode-go`
opencode_effort: high
claude_model: claude-opus-5-5  # Reviewer dan Verifier
claude_effort: medium
verifier_agent: claude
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

**Draf Tier** untuk repo `zweihander`:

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
- Selalu diizinkan di luar Fence: `Cargo.lock`, `docs/LESSONS.md`.

## Yang harus diadaptasi saat `ops/` di-port

- `lib.py`: `REPOS = {"zweihander": "aangwijaya/zweihander"}`, `AGENTS = {"zweihander": "opencode"}`, `GREEN` dengan perintah cargo di atas, dan `CONTRACT_FILES = []`.
- **Gate untuk Rust.** Unit test Rust ditulis di dalam file sumber (`#[cfg(test)]`), bukan di file `*_test.go` atau `*.test.ts`. Pemeriksaan "kode tanpa test" dan pembuktian red harus mengenali pola itu dan `crates/*/tests/`.
- **Image Sandbox:**
  - toolchain Rust di-pin, dengan `rustfmt`, `clippy`, dan target `x86_64-unknown-linux-musl`;
  - compiler C untuk `aws-lc-rs` (dibutuhkan mulai M7/M9);
  - OpenCode CLI dan Claude Code CLI.
- **Warm cache:** `CARGO_HOME/registry` diisi dari `main`. `target/` dibuat per run, karena build Rust berat (pertimbangkan `sandbox_memory` di atas `6g` kalau `clippy --all-targets` kehabisan memori).
- **Prompt:** ganti contoh Go/Svelte di `prompts/worker.md`, `review.md`, dan `verify.md` dengan aturan dari `CLAUDE.md` repo `zweihander`.
- **`AGENTS.md` di repo `zweihander`:** berisi aturan yang sama dengan `CLAUDE.md`, ditambah Gate yang gagal kalau isi keduanya berbeda.

## Setup yang hanya bisa dilakukan Human

1. Buat repo GitHub `aangwijaya/zweihander-ops`, lalu push repo ini.
2. Di `aangwijaya/zweihander`, jadikan `dev` sebagai default branch. Buat ruleset `prod` untuk `main` (PR dengan 1 approval dan check wajib) dan `integration` untuk `dev` (check wajib, tanpa force push).
3. Token agent fine-grained untuk `aangwijaya/zweihander` saja, dengan akses Issues read/write dan Metadata read. Simpan tanpa echo ke `ops/env/agent.gh-token` dengan mode 600.
4. Token Claude dari `claude setup-token`, disimpan dengan cara yang sama.
5. Pastikan OpenCode Go punya batas pengeluaran dan tidak ada top-up otomatis.
6. Pasang Podman rootless, lalu jalankan `ops/sandbox build` dan `ops/run --check-sandbox` setelah `ops/` di-port.
