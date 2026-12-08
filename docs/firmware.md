# Firmware files / Файли прошивки

**EN.** The OpenWrt images are not copied into this repository. They belong to the
[AX1800 port](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800) and are
GPL-2.0 binaries that must come with their source; the port's releases are the right place to
get them, and they may get fixes after this guide was written. Download them from
[the port's releases](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases)
and check the SHA-256 against the release's `sha256sums`.

**UA.** Образів OpenWrt у цьому репозиторії немає. Вони належать
[порту AX1800](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800), це
бінарники під GPL-2.0, які мають поширюватися разом із вихідним кодом, а в релізах порту
можуть з'явитися виправлення. Завантажуйте їх з
[релізів порту](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases)
і звіряйте SHA-256 з файлом `sha256sums` релізу.

## What we used / Що використали ми

| | |
|---|---|
| Release / Реліз | `v25.12.6-1` (OpenWrt 25.12.6) |
| First install / Перше встановлення | `openwrt-qualcommax-ipq60xx-xiaomi_ax1800-squashfs-factory.ubi` |
| SHA-256 of that file / цього файлу | `cda7f639c70ac10fba3cdf433b4df5bf4c7a2dade2071c6fb36b31f14744cfa7` |
| Upgrades later / Подальші оновлення | `...-squashfs-sysupgrade.bin` (from OpenWrt only / лише з OpenWrt) |
| Recovery over TFTP / Відновлення по TFTP | `...-initramfs-uImage.itb` (needs the serial console / потрібна серійна консоль) |

If a newer release exists, use its own checksum, not the one above.
Якщо вийшов новіший реліз, звіряйте з його власною сумою, а не з наведеною вище.
