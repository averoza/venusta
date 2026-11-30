#!/usr/bin/env bash
set -euo pipefail

# Direktori kerja dan output
REPO_ROOT="$(pwd)"
WORKDIR="${REPO_ROOT}/work"
OUTDIR="${REPO_ROOT}/dist"
SRC_DIR="${REPO_ROOT}/assets"

# File target yang akan ditimpa / dimasukkan ke paket
TARGET_FILES=(
  "hyprland.lua"
  "wall-0.png"
  "wall-1.png"
  "wall-2.png"
)

# Pastikan semua file sumber tersedia sebelum memulai
for fname in "${TARGET_FILES[@]}"; do
  if [ ! -f "${SRC_DIR}/${fname}" ]; then
    echo "Error: File sumber '${SRC_DIR}/${fname}' tidak ditemukan." >&2
    exit 1
  fi
done

rm -rf "$WORKDIR" "$OUTDIR"
mkdir -p "$WORKDIR/pkgroot" "$WORKDIR/cache" "$OUTDIR"

# 1. Sinkronkan database pacman dan unduh paket hyprland prebuilt (tanpa compile)
echo "Mengunduh paket hyprland terbaru dari repositori Arch..."
pacman -Sy --noconfirm
pacman -Sw --noconfirm --cachedir "$WORKDIR/cache" hyprland

PKG_SRC="$(find "$WORKDIR/cache" -name 'hyprland-*.pkg.tar.*' ! -name '*.sig' | head -n 1)"
if [ -z "$PKG_SRC" ] || [ ! -f "$PKG_SRC" ]; then
  echo "Error: Gagal menemukan file paket hyprland hasil unduhan." >&2
  exit 1
fi

echo "Paket sumber: $PKG_SRC"

# 2. Ekstrak paket asli hyprland
tar -xf "$PKG_SRC" -C "$WORKDIR/pkgroot"

if [ ! -f "$WORKDIR/pkgroot/.PKGINFO" ]; then
  echo "Error: File .PKGINFO tidak ditemukan di dalam paket." >&2
  exit 1
fi

# 3. Ambil versi asli dari .PKGINFO (contoh: 0.57.2-2) dan sesuaikan pkgver
FULL_VER="$(grep -E '^pkgver = ' "$WORKDIR/pkgroot/.PKGINFO" | head -n 1 | cut -d'=' -f2 | xargs)"
ARCH_PKGVER="${FULL_VER%-*}"
ARCH_PKGREL="${FULL_VER##*-}"
CUSTOM_REL="${ARCH_PKGREL}.custom1"
NEW_FULL_VER="${ARCH_PKGVER}-${CUSTOM_REL}"

# Ambil arsitektur paket dari .PKGINFO (fallback ke x86_64)
PKG_ARCH="$(grep -E '^arch = ' "$WORKDIR/pkgroot/.PKGINFO" | head -n 1 | cut -d'=' -f2 | xargs || true)"
PKG_ARCH="${PKG_ARCH:-x86_64}"

echo "Versi Arch terdeteksi: ${FULL_VER} -> Versi repack: ${NEW_FULL_VER}"

# 4. Timpa file spesifik (hyprland.lua, wall-0.png, wall-1.png, wall-2.png)
mkdir -p "$WORKDIR/pkgroot/usr/share/hypr"

for fname in "${TARGET_FILES[@]}"; do
  SRC_FILE="${SRC_DIR}/${fname}"

  # Cari apakah file sudah ada di dalam paket yang diekstrak
  EXISTING_DEST="$(find "$WORKDIR/pkgroot" -name "$fname" -type f | head -n 1 || true)"

  if [ -n "$EXISTING_DEST" ]; then
    cp -f "$SRC_FILE" "$EXISTING_DEST"
    echo "Menimpa: ${EXISTING_DEST#"$WORKDIR/pkgroot"}"
  else
    cp -f "$SRC_FILE" "$WORKDIR/pkgroot/usr/share/hypr/${fname}"
    echo "Menambahkan ke: /usr/share/hypr/${fname}"
  fi
done

# 5. Perbarui pkgver, ukuran paket, dan hapus .MTREE lama
sed -i "s/^pkgver = .*/pkgver = ${NEW_FULL_VER}/" "$WORKDIR/pkgroot/.PKGINFO"

PKG_SIZE="$(du -sb "$WORKDIR/pkgroot" | awk '{print $1}')"
if grep -q '^size = ' "$WORKDIR/pkgroot/.PKGINFO"; then
  sed -i "s/^size = .*/size = ${PKG_SIZE}/" "$WORKDIR/pkgroot/.PKGINFO"
else
  echo "size = ${PKG_SIZE}" >> "$WORKDIR/pkgroot/.PKGINFO"
fi

# Hapus .MTREE lama agar tidak memicu error integritas checksum setelah file ditimpa
rm -f "$WORKDIR/pkgroot/.MTREE"

# 6. Kemas ulang menjadi .pkg.tar.zst dengan .PKGINFO di root arsip
OUT_PKG="${OUTDIR}/hyprland-${NEW_FULL_VER}-${PKG_ARCH}.pkg.tar.zst"
(
  cd "$WORKDIR/pkgroot"
  META_FILES=(".PKGINFO")
  [ -f ".BUILDINFO" ] && META_FILES+=(".BUILDINFO")
  [ -f ".INSTALL" ] && META_FILES+=(".INSTALL")

  tar --zstd -cf "$OUT_PKG" "${META_FILES[@]}" *
)

echo "Selesai! Paket tersimpan di: ${OUT_PKG}"