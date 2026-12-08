# Zentra Dashboard — Real Estate Overview

## Tujuan dan cakupan

Satu halaman Overview untuk agen dan manajer Real Estate: lihat posisi penjualan, bandingkan aktivitas dua periode, lalu buka daftar Odoo yang menjelaskan angkanya. Pertahankan komposisi pada referensi pengguna (bento netral, funnel biru bergaris, progress bar tiga warna, grafik bertingkat dan dot-matrix, serta panel Insights navy–peach). Desktop mengikuti grid 12 kolom; layar kecil menumpuk kartu tanpa scroll horizontal seluruh halaman. Halaman hidup di webclient repo ini, **Odoo 20**, bukan implementasi terpisah untuk Odoo 18.

## Pendekatan

- **Dipilih: addon read-only di atas Real Estate dan Real Estate Account.** `zentra_dashboard` memakai client action OWL dan layanan ORM Odoo, dengan SVG inline dan SCSS terbatas ke `.o_zentra_dashboard`. Gunakan relasi dan aksi yang tersedia; tidak mengubah proses penjualan maupun pembayaran.
- Menambah relasi Sales Order dan payment gateway akan memungkinkan metrik otorisasi/kanal pembayaran, tetapi memperluas alur bisnis di luar yang dipilih. Tampilan statis atau memakai angka demo sebagai fallback otomatis juga tidak dipilih: data kosong harus tetap terlihat sebagai data kosong.

## Tata letak dan interaksi

```text
Real Estate    [Overview]  Properties  Offers  Viewings  Invoices  Reports
Overview ↻     [Periode utama]  compared to  [Pembanding]  [Interval] [Add widget +]
┌─ Sales Funnel · 8 kolom ──────────────────────┬─ Invoiced Volume · 4 ──┐
│ 5 tahap · garis diagonal · tooltip konversi   │ Total · delta · 3 bar │
│ ✦ Explore  [ Tanya atau pilih /tag        ↵ ] │ status pembayaran      │
├─ Repeat Viewings · 3 ──┬─ Viewings · 5 ───────┼─ Insights · 4 ─────────┤
│ stepped chart          ├─ Prospects · 5 ──────┤ rasio + pembanding     │
└────────────────────────┴─────────────────────┴────────────────────────┘
```

- Periode awal: 30 hari kalender sampai hari ini, dibanding 30 hari sebelumnya. Dua rentang bisa diubah secara independen (maks. 366 hari per rentang); Daily/Weekly/Monthly mengubah pengelompokan grafik, bukan rentang atau total. Gunakan zona waktu pengguna untuk datetime, dengan akhir rentang eksklusif secara internal. Tampilkan dua tanggal aktual, pembanding tidak harus bersebelahan. Delta tidak tersedia bila penyebut nol, bukan `+0%` atau tak hingga.
- Navigasi membuka aksi Properties, Offers, Viewings, Invoices, dan Property Report yang diizinkan. Tombol di judul me-refresh filter aktif. Menu kartu menyediakan tabel data atau tautan ke daftar yang mendasari metrik bila tersedia. Hover dan fokus menampilkan nilai yang sama; tabel data tetap bisa dibuka tanpa mouse. `Add widget +` membuka pengaturan tampil/sembunyi; simpan preferensi di browser untuk user dan database yang sama. Sediakan status loading, error dengan coba lagi, dan keadaan kosong per kartu.
- Explore dapat dilipat. Tag yang disarankan (misalnya `/accepted`, `/sold`, `/paid`, `/viewings`) menjadi chip yang bisa diganti; submit mencari tahap atau aktivitas yang dikenal dan menampilkan ringkasan hitung plus tautan yang relevan. Jika input tidak dikenali, tampilkan tag yang tersedia. Ini analisis lokal berbasis aturan, bukan chatbot atau penjelasan sebab-akibat; tidak ada API eksternal.

## Definisi metrik

| Kartu | Sumber dan definisi | Visual dan drill-down |
|---|---|---|
| **Sales Funnel** | Satu kohort properti unik yang punya **offer terlihat** dengan `create_date` dalam rentang. Dari anggota kohort yang sama, hitung berturut-turut: punya offer; punya offer berstatus `accepted` saat ini (offer ini boleh berasal dari luar rentang); berstatus `sold`; punya invoice pelanggan tertaut berstatus `posted` dan tidak `reversed`; punya setidaknya satu dari invoice tersebut berstatus `paid`. Label akhir **Paid Invoice** bermakna ada invoice yang lunas, bukan semua tagihan properti sudah lunas. Tahap adalah subset dari tahap sebelumnya, bukan jumlah aktivitas independen. Tahap akhir mengikuti hak baca invoice; jika tidak punya, tampilkan “No invoice access” untuk dua tahap itu. | Chart lima tahap, angka dan sumbu berawal nol, pola diagonal dengan gradien aktif. Tooltip menunjukkan hitungan, konversi dan drop-off terhadap tahap sebelumnya bila penyebut tersedia. Klik membuka properti yang masuk tahap tersebut. Label menjelaskan bahwa ini status **saat ini** dari kohort historis, bukan snapshot masa lalu. |
| **Invoiced Volume** | Jumlah nilai invoice pelanggan `posted` dan tidak `reversed`, dengan `invoice_date` dalam periode, `property_id` terlihat dan `company_id` perusahaan aktif. Pakai `amount_total_signed` dalam mata uang perusahaan agar tidak menjumlah mata uang berbeda. Tiga segmen saling lepas: Paid (`paid`), Partially Paid (`partial`), dan Other Outstanding (status lain, termasuk `in_payment`). Bukan kas diterima; draft, refund, dan tagihan komisi tidak dihitung. | Jumlah besar dan delta relatif; tiga bar bergaris dengan label dan nilai langsung; buka daftar invoice dengan filter yang sama. Jika akses baca tidak ada, tampilkan keterangan, bukan nol. |
| **Repeat Viewings** | Untuk setiap bucket di rentang utama, dari calon pembeli unik yang memiliki viewing `done`, bagi jumlah yang sudah memiliki viewing `done` pada tanggal sebelum bucket itu dengan total calon pembeli unik di bucket. Viewing harus terlihat dan propertinya terlihat. Bucket kosong adalah gap, bukan retensi 0%. | Pink stepped area dengan garis arsiran, sumbu tanggal, badge puncak, rincian pembilang/penyebut dan persentase melalui tooltip/tabel. |
| **Viewings / Prospects** | Viewings menghitung jadwal yang tidak dibatalkan berdasarkan `date_start`. Prospects menghitung `partner_id` unik dari jadwal tersebut. Angka utama dihitung untuk seluruh periode; delta absolut memakai periode pembanding. Prospek unik antar-bucket tidak dijumlahkan untuk total periode. | Dua kartu bertumpuk, grafik dot-matrix untuk hingga tujuh bucket terakhir sesuai granularity (Daily = hingga 7 hari), badge periode puncak. Tooltip/tabel memakai angka tepat meskipun jumlah titik dipadatkan. Drill-down ke viewing yang mendasari, bukan seluruh kontak. |
| **Insights** | Rasio offer-stage acceptance = properti dengan offer diterima saat ini dibagi properti dalam kohort. Bandingkan dua hasil dalam poin persentase, dan tampilkan konteks pembilang/penyebut; jika salah satu kohort kosong, jelaskan data yang kurang dan jangan mengarang perubahan. | Kartu gradient navy–peach, angka besar, ringkasan yang berubah sesuai filter. Tanpa estimasi uang atau klaim penyebab yang tidak diukur. |

Mode **Demo** dipilih manual, diberi label persisten pada tampilan, dan mengisi semua widget dengan satu set data sintetis yang konsisten. Demo mengikuti filter dan pengelompokan; tidak membuka record nyata dari angka simulasi. Mode asli selalu default. Gunakan istilah Inggris pada UI sesuai PRD; bungkus label yang ditulis di JS/Python agar dapat diterjemahkan melalui mekanisme standar Odoo.

## Akses, batasan, dan bukti penerimaan

- Pembacaan di bawah user aktif, tanpa `sudo()`. Periksa keanggotaan grup Real Estate di menu dan di method RPC publik; validasi input tanggal serta granularity di server. Properti, offer, viewing, dan invoice harus mengikuti hak baca masing-masing; batasi row yang ditautkan ke properti yang terlihat. Tanpa akses invoice, jangan naikkan hak. Karena model properti tidak memiliki `company_id`, jangan menjanjikan segmentasi perusahaan pada metrik non-invoice; invoice hanya perusahaan aktif. Gunakan hasil agregasi ORM, batasi rentang tanggal, dan jangan kirim daftar ID tak terbatas ke browser untuk drill-down.
- Tidak menambah data pembayaran, Sales Order, penjualan, atau event historis. Tidak menambah penyedia AI, dependensi chart, scheduler, atau integrasi eksternal. Perubahan hanya di addon baru.
- Verifikasi pada DB latihan yang dipilih eksplisit, bukan database `real_estate`. Minimal uji kohort unik dan tahap yang menurun, tanggal batas, nol vs hak baca invoice, dan isolasi agen/perusahaan. Verifikasi asset/widget di webclient desktop dan mobile: filter benar-benar mengubah data, mode demo terpisah, menu & drill-down membuka daftar tepat, grafik dan kontrol dapat dipakai dengan keyboard. Detail API/ORM dan struktur internal diserahkan ke implementasi berdasarkan source Odoo 20 lokal.
