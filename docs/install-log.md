# Our install, step by step / Наше встановлення, крок за кроком

A record of what actually happened on our unit (8 December 2026), with personal data
removed. Запис того, що реально відбувалося на нашому роутері (8 грудня 2026), без особистих даних.

| # | Step / Крок | Result / Результат |
|---|---|---|
| 1 | xmir-patcher, menu 2 (exploit) | `SSH server are activated!` |
| 2 | xmir-patcher, menu 4 (full backup) | mtd0–mtd17 saved; errors for mtd18/19 harmless (UBI volumes) / помилки mtd18/19 нешкідливі |
| 3 | xmir-patcher, menu 6 (permanent SSH) | installed; `cannot load xmir_patcher.ko` (bdata patch) not needed / не знадобився |
| 4 | SSH login / вхід по SSH | `no matching host key type` → `-o HostKeyAlgorithms=+ssh-rsa`; password / пароль `root` |
| 5 | Read-only checks / перевірки | 20 mtd devices; `flag_boot_rootfs=1`, `ubi.mtd=rootfs_1` → **stock in slot B / сток у слоті B**; mtd12 free; `uart_en=1 boot_wait=on bootdelay=3`; no `sha256sum` on the router |
| 6 | Script rewritten (v3) / скрипт переписано | auto slot detection, `cat` transfer, read-back checksum / автовибір слота, передача через `cat`, перевірка зчитуванням |
| 7 | Dry run #1 / сухий прогін №1 | failed before login: paramiko 5 rejects `ssh-rsa` / paramiko 5 не приймає `ssh-rsa` |
| 8 | `pip install "paramiko>=3.4,<4"` (3.5.1), dry run #2 | all checks OK, target mtd12, backup of ART/bdata/crash/APPSBLENV OK |
| 9 | Flash with `--yes`, typed `mtd12` / запис | image SHA-256 on router matched, `ubiformat` 100 %, flags `0` verified |
| 10 | Reboot / перезавантаження | router "missing" for ~15 min: laptop Ethernet had static `192.168.1.25` / на ноуті була статична IP |
| 11 | `netsh interface ip set address "Ethernet" dhcp` | `192.168.31.1` reachable; `ubi.mtd=rootfs`, bootcount confirmed, phy0/phy1 present |
| 12 | Setup / налаштування | timezone, Wi-Fi (WPA2/WPA3), admin password typed by the owner, country, netwd watchdog installed and running |
| 13 | WAN: no address / немає адреси | ISP had bound the old MAC; after the ISP registered the new WAN MAC, internet works / провайдер зареєстрував новий MAC, інтернет працює ([wan-fix](wan-fix.md)) |
| 14 | OpenWrt into slot B too / і в слот B | `scripts/slotb.sh`: all three UBI volumes written to mtd13, settings copied, flags unchanged / записано, налаштування скопійовано |

Lessons / Висновки:
1. Always check the active slot; the port's default (stock in A) was wrong for this unit.
   Завжди перевіряйте активний слот: припущення порту (сток у A) для цього роутера було хибним.
2. Use paramiko 3.x with stock Dropbear. Для стокового Dropbear потрібна paramiko 3.x.
3. Before rebooting into OpenWrt, use a cable and DHCP on the computer.
4. If WAN gets no address, ask the ISP about the MAC first. Якщо WAN без адреси, спершу питайте провайдера про MAC.
   Перед перезавантаженням в OpenWrt під'єднайтеся кабелем, а на комп'ютері ввімкніть DHCP.
