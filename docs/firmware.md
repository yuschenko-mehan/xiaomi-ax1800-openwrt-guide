# Firmware files / Файли прошивки

**EN.** Copies of the exact images we installed are in [`firmware/`](../firmware/) (with source
links, as GPL-2.0 requires). They belong to the
[AX1800 port](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800), which may
publish fixes after this guide was written, so also check
[the port's releases](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases)
and check the SHA-256 against the release's `sha256sums`.

**UA.** Копії саме тих образів, які ми встановили, лежать у [`firmware/`](../firmware/)
(з посиланням на вихідний код, як вимагає GPL-2.0). Вони належать
[порту AX1800](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800), у якого
можуть вийти виправлення, тож перевіряйте також
[релізів порту](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases)
і звіряйте SHA-256 з файлом `sha256sums` релізу.

## What we used / Що використали ми

| | |
|---|---|
| Release / Реліз | `v25.12.6-1` (OpenWrt 25.12.6) |
| First install / Перше встановлення | `openwrt-qualcommax-ipq60xx-xiaomi_ax1800-squashfs-factory.ubi` |
| SHA-256 of that file / цього файлу | `cda7f639c70ac10fba3cdf433b4df5bf4c7a2dade2071c6fb36b31f14744cfa7` |
| Upgrades later / Подальші оновлення | `...-squashfs-sysupgrade.bin`, SHA-256 `7a7b4deae905ebe3e28709a929aae742bc9bbf1ef11c7cdca4b11e4e141b53b6` |
| Recovery over TFTP / Відновлення по TFTP | `...-initramfs-uImage.itb`, SHA-256 `729a34302c205304e9bdc85206eaaf8b3e13633e702d5c4ac7881cdf6c82c9ce` |

If a newer release exists, use its own checksum, not the one above.
Якщо вийшов новіший реліз, звіряйте з його власною сумою, а не з наведеною вище.
