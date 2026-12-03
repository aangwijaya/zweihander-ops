# Control plane di repo terpisah

Zweihander hanya punya satu repo app. Walaupun begitu, Orchestrator, prompt, dan konfigurasinya disimpan di repo terpisah, `zweihander-ops`. Checkout `zweihander/` di dalamnya di-gitignore. Akibatnya, Worker yang bekerja di Agent clone repo `zweihander` tidak pernah melihat atau mengubah aturan yang mengawasinya, dan Policy test control plane berjalan di CI-nya sendiri.

## Considered Options

- **`ops/` di dalam repo `zweihander`.** Ditolak. Path itu harus dijaga lewat Fence dan Tier 3 di setiap Node, dan kesalahan satu glob saja sudah cukup bagi Worker untuk mengubah Gate-nya sendiri.
