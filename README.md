# Team Needs Engine

**Pick a position and a club, set your own elimination tests, and get a shortlist of players with an explanation of why they fit.** Built on real football statistics, with quality as the main filter and club-style fit as an indicative extra.

> Purpose: to study what teams need and what the profile of a transferred player looks like. It does **not** try to predict transfers: big names and coach preferences cannot be predicted from numbers.

## What it does
- Elimination tests in real units (per 90 or %), with the position average shown for every test.
- An "Overall quality" index (mean percentile of the role's metrics) as the default first filter.
- Team results with and without a player (since 2012/13), adjusted for opponent strength and home/away.
- Rankings per test, a correlation explorer, and a case study replicating a "needs a centre-back" scouting reel.
- Optional: other first-division leagues with basic data only, player archetypes, your own CSV import.

## Findings (honest version)
- Backtest on 51 Big-5 moves: club-style fit ranked the signed player above random, but this did not survive quality control or a larger sample (484 moves, all leagues: no better than random).
- Player quality level explains more than the gap to the club profile.

## Data and licences
FBref 2024/25 (Big-5 deep statistics), Transfermarkt (CC0), EA FC 27/26 ratings for speed only (labelled as game ratings). Full table and takedown contact are on the in-app Sources & Licences page.

## Run and test
`make test` runs the data and browser tests on the committed derived data (CI does the same and also checks that `index.html` rebuilds identically from `site/v7.template.html`). `make all` rebuilds the data from raw sources, which are not included in this repository.

## Limits
Deep statistics are one season behind and Big-5 only; league-strength index is indicative (±10–14 points); fit is unvalidated.

------------------

# Team Needs Engine (Bahasa Indonesia)

**Pilih posisi dan klub, atur tes eliminasi sendiri, lalu dapatkan daftar pemain beserta alasan kecocokannya.** Dibangun dari statistik sepak bola nyata; kualitas pemain adalah filter utama, kecocokan gaya klub hanya tambahan indikatif.

> Tujuan: mempelajari kebutuhan tim dan profil pemain yang ditransfer. Alat ini **tidak** memprediksi transfer, karena nama besar dan preferensi pelatih tidak bisa diprediksi dari angka.

## Fitur
- Tes eliminasi dengan satuan asli (per 90 menit atau %), lengkap dengan rata-rata posisi.
- Indeks "Overall quality" sebagai filter pertama bawaan.
- Hasil tim dengan dan tanpa pemain (sejak 2012/13), dikoreksi kekuatan lawan dan kandang/tandang.
- Peringkat per tes, penjelajah korelasi, dan studi kasus yang mereplikasi reel "butuh bek tengah".
- Opsional: liga divisi utama lain (data dasar), arketipe pemain, impor CSV sendiri.

## Temuan (versi jujur)
- Backtest 51 transfer Big-5: kecocokan gaya klub unggul dari acak, tetapi hilang setelah kontrol kualitas dan sampel lebih besar (484 transfer semua liga: tidak lebih baik dari acak).
- Tingkat kualitas pemain lebih menjelaskan daripada selisih dengan profil klub.

## Data dan lisensi
FBref 2024/25, Transfermarkt (CC0), rating EA FC hanya untuk kecepatan (ditandai sebagai rating game). Tabel lengkap dan kontak takedown ada di halaman Sources & Licences.

## Jalankan dan uji
`make test` menjalankan tes data dan browser pada data turunan yang disertakan (CI melakukan hal yang sama dan memastikan `index.html` terbangun identik dari `site/v7.template.html`). `make all` membangun ulang data dari sumber mentah yang tidak disertakan di repo ini.

## Keterbatasan
Statistik mendalam tertinggal satu musim dan hanya Big-5; indeks kekuatan liga indikatif; kecocokan belum tervalidasi.
