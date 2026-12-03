# Workflow Zweihander

Dokumen ini menjelaskan bagaimana satu manusia dan beberapa **Coding Agent** membangun Zweihander dari control plane ini. Metodenya diambil dari `BLUEPRINT-ENTERPRISE.md`. Istilah produk (Rule, Finding, Exposure, Coding Agent, dan lainnya) didefinisikan di `GLOSSARY.md` milik repo `zweihander`, bukan di sini. Kata "agent" tanpa keterangan tidak dipakai. Gunakan nama perannya: Lead agent, Worker, Reviewer, atau Verifier.

## Peran

**Human**:
Orang yang memutuskan apa yang dibangun, memegang semua secret, memberi label `run`, dan me-merge tier 3 serta setiap Release.
_Avoid_: user, operator, owner

**Lead agent**:
Sesi Claude Code interaktif yang bekerja bersama Human. Lead agent merencanakan, menulis Node, memverifikasi fakta ke dokumentasi resmi, dan meneruskan verdict. Ia tidak pernah melakukan Dispatch.
_Avoid_: supervisor, orchestrator, manager

**Orchestrator**:
Program deterministik (`ops/run`) yang memilih Node yang siap, menyiapkan Sandbox, menjalankan Gate, push, dan membuka PR. Orchestrator adalah kode, bukan model.
_Avoid_: runner, scheduler, supervisor

**Worker**:
Coding Agent yang mengerjakan satu Node. Untuk Zweihander, Worker adalah OpenCode dengan DeepSeek.
_Avoid_: builder, coder

**Reviewer**:
Sesi read-only dari Coding Agent lain (Claude Code) yang me-review PR hanya berdasarkan issue dan diff.
_Avoid_: critic, cross-reviewer

**Verifier**:
Langkah Orchestrator yang memeriksa setiap kriteria Node, menimbang temuan Reviewer, lalu menyabotase test. Langkah ini dijalankan oleh Claude Code di Sandbox, pada clone tersendiri.
_Avoid_: QA agent, tester

## Pekerjaan

**Node**:
Satu issue GitHub yang membawa Fence, dependency nyatanya, dan check-nya. Node adalah unit yang dijalankan Orchestrator.
_Avoid_: task, ticket, job

**Node graph**:
Graf dependency Node yang masih terbuka, dihitung dari GitHub (`blocked_by`). Graf ini menentukan Node mana yang siap berikutnya.
_Avoid_: task graph, backlog

**Node loop**:
Siklus di dalam satu Node: tulis check dan lihat gagal, implementasi, Gate, lalu ulangi atau eskalasi.
_Avoid_: iteration

**Fence**:
Kumpulan path yang boleh diubah sebuah Node.
_Avoid_: scope (dipakai Zweihander untuk daftar Target), allowlist

**Gap**:
Node yang dibuat karena penghalangnya berada di luar Fence Node lain. Gap dijalankan sebelum Node yang dibukanya.
_Avoid_: follow-up, side task

**Handoff**:
Laporan terstruktur yang ditulis Worker di akhir run: apa yang berubah, apa yang dites, dan apa yang tidak bisa dikerjakan.
_Avoid_: summary, PR description

**Gate**:
Pemeriksaan berbasis kode oleh Orchestrator terhadap run yang selesai: Fence, secret, bukti red, dan perintah green.
_Avoid_: CI (CI adalah run GitHub pada PR), validation

**Tier**:
Seberapa mahal sebuah perubahan untuk dibatalkan. Tier dihitung dari path-nya dan menentukan siapa yang harus menyetujui merge.
_Avoid_: risk level, priority

**Dispatch**:
Sinyal dari Human bahwa satu Node boleh dijalankan sekarang, berupa label `run` dari akun Human. Dispatch dari akun lain ditolak.
_Avoid_: trigger, kick off, schedule

**Interrupted**:
Node yang run-nya berhenti karena Orchestrator sendiri berhenti, bukan karena pekerjaan Node itu. Node seperti ini dijalankan ulang sekali, lalu diserahkan ke Human.
_Avoid_: failed, stopped

**Re-armed**:
Node yang dikirim kembali oleh Human dengan label `run` untuk dikerjakan ulang di branch yang sama.
_Avoid_: retried, reset

**Integration branch**:
Branch tujuan merge Node. Untuk Zweihander namanya `dev`.
_Avoid_: staging

**Release**:
PR yang di-merge Human untuk memindahkan Integration branch ke `main`.
_Avoid_: deploy, promotion, sync

## Isolasi

**Sandbox**:
Container Podman rootless tempat Worker, Reviewer, Verifier, dan semua perintah dari worktree dijalankan. Sandbox tidak punya akses ke secret, file Human, atau jaringan di luar Egress allowlist.
_Avoid_: container (itu implementasinya), jail, VM

**Egress allowlist**:
Satu-satunya tujuan jaringan yang bisa dijangkau dari Sandbox.
_Avoid_: firewall rules, whitelist

**Agent clone**:
Salinan repo per Node tempat Worker membuat commit di dalam Sandbox. Orchestrator mengambil commit dari salinan ini tanpa menjalankan apa pun di dalamnya.
_Avoid_: worktree, fork

**Warm cache**:
Cache dependency (registry cargo) yang diisi Orchestrator di host dan hanya dibaca oleh Sandbox.
_Avoid_: shared cache

## Pengawasan

**Audit ledger**:
Catatan append-only yang anti-ubah tentang apa yang dilakukan dan diputuskan Orchestrator.
_Avoid_: log, history

**Daily budget**:
Batas total biaya yang dilaporkan Coding Agent dalam satu hari, dihitung sejak tengah malam waktu Jakarta.
_Avoid_: cost limit (satu run punya batasnya sendiri)

**Pause**:
Penahanan pekerjaan baru untuk satu Coding Agent sampai kuota langganannya pulih.
_Avoid_: stop (itu kill switch Human)

**Policy test**:
Test terhadap aturan control plane sendiri (Tier, Egress allowlist, batas) yang gagal kalau sebuah perubahan melonggarkan aturan itu melewati batasnya.
_Avoid_: lint, config check
