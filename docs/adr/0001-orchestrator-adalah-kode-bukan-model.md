# Orchestrator adalah kode, bukan model

Banyak setup multi-agent membiarkan LLM memutuskan Coding Agent mana yang bekerja berikutnya. Di sini Orchestrator (`ops/run`) adalah kode deterministik. Ia menghitung Node yang siap dari GitHub, menjalankan Gate, dan menjadi satu-satunya yang melakukan push atau membuka PR. Lead agent merencanakan bersama Human dan meneruskan verdict, tetapi tidak pernah melakukan Dispatch. Dengan begitu, tidak ada model yang bisa memutuskan untuk melewati Gate, melebarkan Fence, atau me-merge, dan setiap langkah bisa direproduksi dari state GitHub. Prinsip ini sama dengan ADR 0008 di repo `zweihander`: keputusan yang harus benar dibuat oleh kode, bukan oleh model.

## Consequences

- Menambah jenis langkah baru berarti mengubah `ops/run`, bukan mengubah prompt.
