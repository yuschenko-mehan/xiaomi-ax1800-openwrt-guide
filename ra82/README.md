# OpenWrt на Xiaomi Mesh System AX3000 (RA82): ⚠️ НЕ ПРОТЕСТОВАНО

> **EN: UNTESTED.** Extra, prepared in advance for a Xiaomi Mesh System AX3000 (RA82, the
> international RA80). Nobody has publicly installed this port on an RA82 yet, including us.
> `flash_ra82.py` checks model, secure boot and board config and stops before writing if anything
> differs. Use at your own risk. This section will be updated after the first real install.

> **UA: НЕ ПРОТЕСТОВАНО.** Це додатковий розділ. Ми ще не прошивали RA82, і публічно цей порт на
> RA82 ніхто не ставив. Розділ оновимо після першого реального встановлення.

> ⚠️ **Чесно про ризик.** RA82 це міжнародна версія RA80 (та сама плата IPQ5018 + QCN6102,
> так вважають xmir-patcher і форум OpenWrt). Для **RA80** є робочий неофіційний порт
> OpenWrt 25.12.6 (той самий автор, що й для вашого AX1800). Але **на RA82 його ще ніхто
> публічно не ставив**. Один користувач форуму отримав на своєму RA82 «Kernel image
> authentication failed», тобто, ймовірно, увімкнений secure boot. Тому скрипт спершу
> **перевіряє** ваш екземпляр і зупиняється, якщо щось не так. Перевірки нічого не пишуть.

## Що в теці

| Файл | Для чого |
|---|---|
| `firmware/...-squashfs-factory.ubi` | Перше встановлення зі стоку (скрипт пише його в неактивний слот) |
| `firmware/...-squashfs-sysupgrade.bin` | Оновлення з уже встановленого OpenWrt |
| `firmware/...-initramfs-uImage.itb` | Запуск з RAM по TFTP, лише з UART-консоллю (аварійний шлях) |
| `firmware/SHA256SUMS` | Контрольні суми (звірено після завантаження) |
| `flash_ra82.py` | Бекап усіх розділів + перевірки + запис (по SSH, як на AX1800) |

Образи: реліз **v25.12.6-1** порту
[Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases/tag/v25.12.6-1),
без змін. OpenWrt 25.12.6, LuCI, адреса **192.168.31.1**, пароля root немає (задайте одразу),
Wi-Fi вимкнений до налаштування.

## Що взяти з собою в село

1. Ноутбук з Ethernet і кабель. Python 3, `pip install paramiko`.
2. Цю теку `ra82` і [xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher) (скачайте вдома, у селі може не бути інтернету).
3. **Стокову прошивку RA82** (файл `.bin` з сайту Xiaomi або з форуму 4PDA, тема Xiaomi AX3000)
   і програму **MIWIFIRepairTool**. Це ваш план Б: якщо роутер не завантажиться, його можна
   відновити кнопкою Reset по TFTP без розбирання.
4. Флешку для бекапу.
5. Не обов'язково: USB-UART адаптер **1,8 В** (не 3,3 В!). Без нього теж можна.

## Кроки

**1. SSH.** Ноутбук кабелем у LAN-порт RA82. Запустіть xmir-patcher: `python menu.py`,
пункт 1 (IP `192.168.31.1`), пункт 2 (connect/exploit). RA82 є в його списку. Запам'ятайте пароль root,
який він покаже.

**2. Сухий прогін (нічого не пише, лише перевірки + повний бекап ~140 МБ):**
```
cd ra82
python flash_ra82.py --image firmware/openwrt-qualcommax-ipq50xx-xiaomi_ax3000-squashfs-factory.ubi --sha256 4d6090b5e1e9ef54789a26cdb2c0dcb7a3a1731e19c6a711dc1d0855159ab027
```
Скрипт перевірить: модель RA82, **secure boot**, що стокове ядро вантажить `config@mp02.1`
(як RA80), розмітку слотів, активний слот. Якщо бачите `[СТОП]` — далі не йдіть, надішліть
мені вивід. Бекап одразу скопіюйте на флешку. **Не публікуйте його** (там MAC, серійник, паролі).

**3. Запис.** Та сама команда + `--yes`. Скрипт попросить ввести ім'я mtd (наприклад `mtd18`).
Потім: `ssh root@192.168.31.1 reboot` і чекайте 3 хвилини.

**4. Перший вхід.** `ssh root@192.168.31.1` → `passwd`. Далі LuCI: `http://192.168.31.1`.
Перевірка, що завантаження підтверджене: `logread | grep bootcount`.
Налаштування як на AX1800: [`docs/first-setup.uk.md`](../docs/first-setup.uk.md). Wi-Fi: увімкніть і radio, і
`default_radio0/1` (у 25.12 обидва вимкнені).

## Якщо щось пішло не так

- **OpenWrt не піднявся:** Xiaomi U-Boot після кількох невдалих спроб сам повертається на сток
  (у другому слоті він не чіпається). Почекайте 5–10 хвилин.
- **Не повернувся:** MIWIFIRepairTool + стокова RA82 `.bin`: вимкнути, затиснути Reset, увімкнути,
  тримати ~10 с, доки не заблимає. Так на форумі відновлювали RA82 тричі.
- **Повернутися на сток з OpenWrt:** `fw_setenv flag_boot_rootfs <слот стоку>; fw_setenv flag_last_success <той самий>; reboot`
  (номер слоту скрипт показав: `rootfs`=0, `rootfs_1`=1).

## Інтернет (WAN) і вотчдог

- Порт тестувався автором лише як точка доступу; режим роутера (WAN) на RA80/RA82 ще ніхто не
  описав. Інтерфейс називається так само, `wan`, тому інструкція [`docs/wan-fix.md`](../docs/wan-fix.md)
  підходить без змін: якщо інтернету немає, найімовірніше провайдер прив'язаний до MAC стокової
  прошивки (дізнатися новий MAC: `ip link show wan`).
- Вотчдог [`netwd/`](../netwd/) підходить: RA82 це aarch64, використовується `netwd-aarch64`.
  Встановлення те саме (`install.sh`).

## Другий слот

**На RA82 НЕ пишіть OpenWrt у другий слот** (скрипт [`scripts/slotb.sh`](../scripts/slotb.sh) від AX1800 тут не використовуйте).
Стоку в другому слоті це єдина страховка без паяльника. До того ж оновлення (`sysupgrade`) цього
порту завжди пише слот A. Якщо сток був у слоті A, перше оновлення OpenWrt його затре:
скрипт про це попередить.
