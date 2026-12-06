# Humanizer (gabungan ID + EN)

Skill agen untuk menyunting teks yang terasa ditulis AI, dalam bahasa Indonesia dan
Inggris. Instruksi untuk agen ada di `SKILL.md`. Berkas ini mencatat asal-usul dan
keputusan penggabungan.

## Sumber (dibekukan 12 November 2026)

| Repo | Commit | Versi | Lisensi |
|---|---|---|---|
| adhiprib/humanizer-indonesia (A) | `62fe1ae` | 1.7, `metrik.py` 1.4 | MIT, `LICENSES/LICENSE-humanizer-indonesia-adhiprib` |
| apissaj/humanizer-id (B) | `eecbe0d` | 1.6.0, 465 kaidah | MIT, `LICENSES/LICENSE-humanizer-id-apissaj` |
| blader/humanizer (C) | `b48c832` | 4.0.0 | MIT, `LICENSES/LICENSE-humanizer-blader` |

## Hasil analisis sebelum penggabungan

- **A dan B saling melengkapi, tumpang tindihnya kecil.** Pada teks uji yang sama, A
  menangkap konektor bertumpuk, verba ringan, ritme seragam, triplet, kalimat pendek
  lepas, dan frasa kosong. B menangkap *bertujuan untuk*, *di era*, dan *dapat
  disimpulkan bahwa*. Yang tertangkap oleh keduanya hanya *analisa*, *efektifitas*, dan
  *bukan berarti*.
- **Tes B lulus 28/28**, tetapi B punya positif palsu yang nyata pada prosa manusia
  (*Karena itu,*, *, sehingga*, *-nya* yang beranteseden, *saya* di dalam kutipan).
- **Autofix B tidak aman.** Ia mengambil saran pertama dari semua kategori. Contohnya,
  "Oleh karena itu, dapat disimpulkan bahwa" berubah menjadi "Oleh karena itu, Dengan
  demikian,". Kategori kata baku pun memuat penggantian yang mengubah makna
  (*metodologi → metode*, *ampun → maaf*).
- **C adalah induk A**, jadi alur draf → audit → revisi sudah sejalan dan C dapat dipakai
  apa adanya untuk bahasa Inggris.
- **Ukuran prompt.** SKILL.md A (68 KB) dan B (97 KB) tidak bisa sama-sama dimuat
  penuh. B memakai format lebar (bagian A sampai BU) yang lebih cocok dicari per ID
  daripada dibaca utuh.

## Keputusan

1. **Satu skill, router bahasa.** EN memakai C tanpa diubah. ID memakai A sebagai tulang
   punggung karena tujuan *humanizer* adalah teks yang tidak terasa AI. B menjadi lapisan
   kaidah baku.
2. **Dari B diambil:** mode kerja (diperluas menjadi 6 dan dipetakan ke preset kedua
   skrip), aturan integritas, format luaran dengan tabel selisih, auditor 465 kaidah,
   rujukan Badan Bahasa, preset kampus, dan modul jurnal.
3. **`lint.py` hanya mengaudit.** `--fix`/`--write` diblokir oleh pembungkus. Positif palsu
   yang diketahui didaftar di `SKILL.md` bagian 5.
4. **Pemuatan bertahap.** `SKILL.md` ringkas. Panduan A dibaca penuh untuk penyuntingan,
   sedangkan kaidah B (`id/kaidah-baku.md`) dicari per ID saat diperlukan.
5. **Konflik yang diputuskan:**
   - Menambah detail: jalur ID **tidak boleh** (A dan B), jalur EN mengikuti C 4.0.
   - Preset suara PRIB bukan bawaan, hanya dipakai bila penulisnya PRIB atau diminta.
   - *bila → jika* dan larangan *saya* hanya berlaku di mode Akademik dan Ajar.
   - Luaran memakai struktur B, ditambah tabel metrik sebelum/sesudah dan daftar keputusan
     diksi dari A.
6. **Tidak dibawa:** versi portabel A (`portable/`), `PROMPT.md` B, paket PyPI/CI/tes B,
   folder `work/` B, data B yang duplikat, gambar sosial, manifest plugin C. Semua itu
   untuk distribusi, bukan untuk pemakaian agen.

## Struktur

```
SKILL.md                     router + alur ID terpadu
en/humanizer-en.md           C, utuh
id/panduan-langkah.md        isi SKILL.md A mulai "Prinsip dasar" (path disesuaikan)
id/katalog-ai-tells.md       A references/id-ai-tells.md
id/kaidah-baku.md            B SKILL.md bagian 3 dan 4 (path disesuaikan)
id/rujukan/                  B references/
id/suara/voice-prib-id.md    A references/voice-prib-id.md
id/jurnal/                   B jurnal/ (SKILL.md → PANDUAN.md)
scripts/metrik.py            A, utuh
scripts/lint.py              pembungkus baru (audit saja, UTF-8)
scripts/humanizer_id/        B paket engine + data, utuh
```

## Menambah preset suara sendiri

Kumpulkan tulisan sendiri yang dibuat tanpa AI. Buat `id/suara/voice-<nama>-id.md` dengan
struktur `voice-prib-id.md` (asal korpus, metrik sasaran, penanda suara, yang bukan suara
Anda). Bila perlu, setel ambang `PRESET` di `scripts/metrik.py` dengan menjalankannya pada
beberapa tulisan Anda. Lalu minta agen memakai preset itu.

## Memperbarui dari hulu

Clone ketiga repo, lalu ulangi pemetaan di bagian Struktur. Path yang ditulis ulang:
`references/id-ai-tells.md → id/katalog-ai-tells.md`,
`references/voice-prib-id.md → id/suara/voice-prib-id.md`,
`references/ → id/rujukan/` (khusus berkas dari B),
`data/kalke-indonesia.json → scripts/humanizer_id/data/kalke-indonesia.json`,
`scripts/audit.py → scripts/lint.py`, dan `jurnal/scripts → id/jurnal/scripts`.
Setelah itu, uji ulang `metrik.py` dan `lint.py` pada satu teks.
