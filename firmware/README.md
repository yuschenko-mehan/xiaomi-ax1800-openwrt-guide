# Firmware images / Образи прошивки

Unmodified copies of the release **v25.12.6-1** of the
[AX1800 OpenWrt port](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases/tag/v25.12.6-1)
(OpenWrt 25.12.6), the exact files installed on our router. Check `SHA256SUMS` before use.

Незмінені копії релізу **v25.12.6-1** порту (OpenWrt 25.12.6), саме ті файли, що стоять на нашому
роутері. Перед використанням звірте `SHA256SUMS`.

| File / Файл | Use / Для чого |
|---|---|
| `...-squashfs-factory.ubi` | first install from stock or into the other slot (`ubiformat`) / перше встановлення зі стоку або в інший слот |
| `...-squashfs-sysupgrade.bin` | upgrade from a running OpenWrt (`sysupgrade`) / оновлення з робочого OpenWrt |
| `...-initramfs-uImage.itb` | boot from RAM over TFTP, recovery (serial console) / завантаження з RAM по TFTP, відновлення |

**Source code / Вихідний код (GPL-2.0):** these binaries were built by the port's author from
[Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800 at tag v25.12.6-1](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/tree/v25.12.6-1)
(commit `9d422180d4496a1d844693e5e511a6744b858d14`) together with OpenWrt 25.12.6. All credit
for the port goes to its author. If a newer release exists there, prefer it.

Ці бінарники зібрав автор порту з вихідного коду за посиланням вище разом з OpenWrt 25.12.6.
Якщо там вийшов новіший реліз, беріть його.
