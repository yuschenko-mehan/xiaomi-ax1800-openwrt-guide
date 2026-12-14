# OpenWrt on the Xiaomi Mi Router AX1800 (RM1800): a field-tested install guide

**English** · [Українська](README.uk.md)

This is a step-by-step account of installing OpenWrt 25.12.6 on a Xiaomi Mi Router
AX1800 (model RM1800, Qualcomm IPQ6018) running the Chinese stock firmware 1.0.394.
It follows the
[official instructions of the AX1800 port](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/blob/HEAD/docs/ax1800-rm1800/install.md)
and adds what we ran into on a second unit, plus two tools:

- [`scripts/flash_openwrt.py`](scripts/flash_openwrt.py) backs up the critical partitions,
  works out which slot the stock firmware runs from, and writes OpenWrt into the **other**
  slot over SSH, with checks at every step. It runs on Windows, Linux or macOS.
- [`firmware/`](firmware/) holds the exact OpenWrt images we installed (unmodified port release, with checksums and source links).
- [`scripts/slotb.sh`](scripts/slotb.sh) optionally writes OpenWrt into the second slot too and copies your settings there.
- [`netwd/`](netwd/) is a small internet watchdog for the router. It re-raises the WAN
  when the connection drops and reboots once as a last resort.

> ⚠️ **Read this first.**
> - The AX1800 port is **unofficial and experimental**. It is not part of the OpenWrt
>   project and has been tested on very few units. Flashing can brick your router, and
>   you do it at your own risk. Nobody here can replace a dead router.
> - **Never erase or write `0:ART` (mtd8) or `bdata` (mtd9).** They hold the Wi-Fi
>   calibration, MAC addresses and serial number of *your* unit and cannot be recovered
>   from anywhere else. Back them up, keep the backup offline, and **never publish it**.
> - The only real recovery path is the serial console (header **J3**, **1.8 V** logic).
>   A 3.3 V adapter can damage the SoC.
> - Run the new firmware for a few days before you rely on it.

> 🆕 **Extra, UNTESTED:** [`ra82/`](ra82/) has images, a flashing script and a guide prepared in advance for the Xiaomi Mesh System AX3000 (**RA82**). Not flashed by us yet.


## Contents

1. [What you need](#1-what-you-need)
2. [Open SSH and back up (xmir-patcher)](#2-open-ssh-and-back-up-xmir-patcher)
3. [Find the active slot](#3-find-the-active-slot-the-most-important-step)
4. [Prepare the computer](#4-prepare-the-computer)
5. [Dry run](#5-dry-run-nothing-is-written)
6. [Flash](#6-flash)
7. [First boot](#7-first-boot)
8. [First setup in LuCI](#8-first-setup-in-luci)
9. [Wi-Fi, country and transmit power](#9-wi-fi-country-and-transmit-power)
10. [Internet watchdog (netwd)](#10-internet-watchdog-netwd)
    - [Optional: OpenWrt in both slots](#10a-optional-openwrt-in-both-slots)
11. [Rollback, upgrades, recovery](#11-rollback-upgrades-recovery)
12. [Troubleshooting](#12-troubleshooting)
13. [Credits and license](#13-credits-and-license)
14. [Support the author](#14-support-the-author)

## 1. What you need

| Item | Notes |
|---|---|
| Xiaomi Mi Router AX1800, model **RM1800** | Ours ran stock 1.0.394 (CN). Other versions may behave differently. |
| A computer with an Ethernet port and cable | Windows 10/11 was used here; Linux and macOS work the same way. |
| Python 3 | For xmir-patcher and `flash_openwrt.py`. |
| [xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher) | Opens SSH on the stock firmware and makes a full backup. |
| Firmware image | In [`firmware/`](firmware/) of this repo (release `v25.12.6-1` of the [AX1800 port](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/releases), unmodified, with `SHA256SUMS`), or newer from the port. |
| Recommended: a **1.8 V** USB-UART adapter | Not needed for the install itself, but it is the only way back if the router does not boot. |

## 2. Open SSH and back up (xmir-patcher)

1. Connect the computer to the router (Wi-Fi or a LAN port) so that the stock web panel
   opens at `http://192.168.31.1`.
2. Download and start xmir-patcher (`run.bat` on Windows, `python3 menu.py` elsewhere).
3. Menu **2, Connect to device (install exploit)**. Enter the web panel password when
   asked. Success ends with `#### SSH server are activated! ####`.
4. Menu **4, Create full backup**. All partitions are saved in xmir-patcher's `backups/`
   folder. On our unit errors for `mtd18` and `mtd19` at the end were harmless: those are
   UBI volumes inside other partitions, not separate flash areas.
5. Menu **6, Install permanent SSH**. The message `ERROR: cannot load xmir_patcher.ko`
   about the extra bdata patch can appear; it was not needed for this install.
6. **Copy the `backups/` folder to a USB stick or cloud storage now.**

The root password that xmir-patcher sets for these models is **`root`**. Stock
Dropbear only offers an old `ssh-rsa` host key, so modern OpenSSH needs one extra option:

```sh
ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1
```

Nothing appears on screen while you type the password. That is normal for SSH.

## 3. Find the active slot (the most important step)

The router has two firmware slots:

| Slot | Partition | Device | `flag_boot_rootfs` |
|---|---|---|---|
| A | `rootfs` | mtd12 | `0` |
| B | `rootfs_1` | mtd13 | `1` |

The port's guide assumes the stock firmware runs from slot A and writes OpenWrt to slot B
(mtd13). **On our unit the stock firmware was running from slot B.** Following the guide
literally would have overwritten the working firmware. Check yours in the stock SSH
shell (these commands only read):

```sh
cat /proc/mtd                         # mtd12 "rootfs", mtd13 "rootfs_1", mtd8 "0:ART", mtd9 "bdata"
cat /proc/cmdline                     # look for ubi.mtd=rootfs or ubi.mtd=rootfs_1
nvram get flag_boot_rootfs            # 0 = slot A, 1 = slot B; must agree with cmdline
cat /sys/class/ubi/ubi*/mtd_num       # the target slot must NOT be listed here
nvram get uart_en; nvram get boot_wait; nvram get bootdelay   # want 1, on, 3
```

- `ubi.mtd=rootfs` and flag `0`: stock is in A, **write OpenWrt to mtd13**, flags `1`.
- `ubi.mtd=rootfs_1` and flag `1`: stock is in B, **write OpenWrt to mtd12**, flags `0`.
  This is what we did. The port author calls this case untested; on our unit it
  booted on the first try.
- If `uart_en`, `boot_wait` and `bootdelay` are not `1`, `on`, `3`, set them, or the
  serial console will not be able to stop U-Boot:
  `nvram set uart_en=1; nvram set boot_wait=on; nvram set bootdelay=3; nvram commit`.

`flash_openwrt.py` does all of these checks itself and refuses to run if anything
disagrees.

## 4. Prepare the computer

1. Make a working folder, for example `%USERPROFILE%\Downloads\openwrt-ax1800`.
2. Put in it `flash_openwrt.py` from this repository, the `...-squashfs-factory.ubi`
   image and `sha256sums` from the port's release.
3. Install the SSH library. **Use paramiko 3.x, not 5.x:**

   ```sh
   python -m pip install "paramiko>=3.4,<4"
   ```

   paramiko 5 dropped support for `ssh-rsa` host keys, and the stock Dropbear offers
   nothing else. With paramiko 5 the script stops before it even logs in. We used 3.5.1.

## 5. Dry run (nothing is written)

```sh
python flash_openwrt.py --image openwrt-qualcommax-ipq60xx-xiaomi_ax1800-squashfs-factory.ubi --sha256 "<the line for this file from sha256sums>"
```

Enter the root password (`root`) when asked. The script output is in Ukrainian; it does
the following and stops at the first problem:

1. Checks the image's SHA-256 on the computer.
2. Checks that the model is `RM1800` and that the partition table is the expected one.
3. Reads the active slot from `/proc/cmdline` and `flag_boot_rootfs`; they must agree.
   The target is the other slot, restricted to mtd12 or mtd13.
4. Checks that the target is not attached to UBI (not in use).
5. Checks `uart_en` and `boot_wait`.
6. Backs up `0:ART`, `bdata`, `crash` and `0:APPSBLENV` into `router-backup/`, plus
   `nvram show` and a `SHA256SUMS` file, and checks every file's size.
7. Prints the plan (`ubiformat` command and the six flags) and ends with
   `[OK, СУХИЙ ПРОГІН]` ("OK, dry run").

Read the plan. The `ЦІЛЬ` ("target") line must name the slot the stock firmware is
**not** running from.

## 6. Flash

Run the same command with `--yes` added:

```sh
python flash_openwrt.py --image openwrt-qualcommax-ipq60xx-xiaomi_ax1800-squashfs-factory.ubi --sha256 "<line>" --backup-dir ./router-backup-2 --yes
```

1. Enter the root password.
2. When asked `Для запису введіть точно 'mtd12'` ("to write, type exactly 'mtd12'"), type
   the device it names and press Enter. Anything else aborts.
3. The script streams the image to `/tmp` with `cat` (stock firmware may lack `scp` and
   has no `sha256sum`), reads it back to verify the SHA-256, runs `ubiformat`, sets the
   flags, commits nvram and reads the flags back.
4. Wait for `[OK] OpenWrt записано ...`. **Do not close the window or power off the
   router while it writes.**

What the script sets (for our case, OpenWrt in slot A):

```
ubiformat /dev/mtd12 -f /tmp/openwrt_factory.ubi -y
nvram set flag_boot_rootfs=0
nvram set flag_last_success=0
nvram set flag_boot_success=1
nvram set flag_ota_reboot=0
nvram set flag_try_sys1_failed=0
nvram set flag_try_sys2_failed=0
nvram commit
```

## 7. First boot

**Before rebooting, connect the computer to a LAN port with a cable** (not the WAN
port). OpenWrt starts with Wi-Fi disabled, so you lose any Wi-Fi connection to the router.

Reboot (`reboot` over SSH, or power cycle) and wait 1 to 3 minutes. The LED should become
steady blue.

**Pitfall that cost us 15 minutes:** if your Ethernet adapter has a manually set IP
address from another subnet (ours had `192.168.1.25`), the router looks dead. OpenWrt
on this port uses `192.168.31.1/24` and hands out addresses by DHCP. On Windows, switch the
adapter back to DHCP in an administrator PowerShell:

```powershell
netsh interface ip set address "Ethernet" dhcp
```

Also remove the old SSH host key, because it changes: `ssh-keygen -R 192.168.31.1`.

Then check (root has **no password** yet, and the `+ssh-rsa` options are no longer needed):

```sh
ssh root@192.168.31.1
cat /proc/cmdline                  # ubi.mtd= now names the slot you wrote
logread | grep bootcount           # boot confirmed, so no automatic fallback to stock
fw_printenv | grep '^flag_'
dmesg | grep -E 'Memory:|FW memory mode'
ls /sys/class/ieee80211/           # phy0 phy1
```

## 8. First setup in LuCI

Open `http://192.168.31.1`, user `root`, empty password.

1. **System → Administration → Router Password**: set a password first. From now on it
   is needed for LuCI and SSH.
2. **System → System → Timezone**: pick yours.
3. **Internet:** plug the ISP cable into the **WAN** port. WAN is a DHCP client by
   default. For PPPoE: **Network → Interfaces → wan → Edit → Protocol: PPPoE**, enter
   the ISP login, **Save**, then **Save & Apply**. If WAN gets no address, see
   [docs/wan-fix.md](docs/wan-fix.md): in our case the ISP had to register the new MAC.

A step-by-step version with every menu item translated into Ukrainian is in
[docs/first-setup.uk.md](docs/first-setup.uk.md). Our own install, step by step with results, is in
[docs/install-log.md](docs/install-log.md); firmware files and checksums are in [docs/firmware.md](docs/firmware.md).

## 9. Wi-Fi, country and transmit power

**Network → Wireless.** `radio0` is 5 GHz, `radio1` is 2.4 GHz. For each radio press
**Edit**:

- *Device Configuration → Advanced Settings → Country Code*: **the country where the
  router is used.** The country code decides the allowed channels and maximum power.
  Setting another country's code to get more power usually breaks local radio rules.
- *Device Configuration → General Setup → Maximum transmit power*: the highest value in
  the list, or leave it on the driver default (the maximum allowed).
- 5 GHz: channel 36 to 48 or 149 to 165 and width 80 MHz were tested; 2.4 GHz with
  20 MHz.
- *Interface Configuration → General Setup → ESSID*: network name.
- *Wireless Security → Encryption*: `WPA2-PSK/WPA3-SAE Mixed` (or `WPA2-PSK`), and a key
  of at least 8 characters.
- **Save**, then **Enable** if the network shows *Disabled*, then **Save & Apply** at the
  bottom of the page.

The real ceiling is set by the board's calibration data in `0:ART`, about 20 to 23 dBm,
whatever the regulatory limit says. `iw dev` shows the actual `txpower`.

The same from SSH:

```sh
for r in radio0 radio1; do uci set wireless.$r.country='XX'; uci set wireless.$r.disabled='0'; done
for i in default_radio0 default_radio1; do
  uci set wireless.$i.ssid='your-ssid'
  uci set wireless.$i.encryption='sae-mixed'
  uci set wireless.$i.key='your-passphrase'
  uci set wireless.$i.disabled='0'
done
uci commit wireless; wifi reload
```

Set the root password interactively (`passwd` in a normal SSH session or in LuCI). The
port's author found that piping a password into `passwd` stores a wrong one.

## 10. Internet watchdog (netwd)

Only useful when the router is your main router (ISP cable in WAN). In access point mode
there is no WAN, so leave it out.

How it works: every 20 s it opens a TCP connection to `1.1.1.1:443`, `8.8.8.8:53` or
`9.9.9.9:53`. After 4 failures in a row it runs `ifup wan`. After 3 such attempts it
reboots **once**, and only if the internet had worked since it started, so a missing ISP
never causes a reboot loop. Events go to the system log.

The binaries are static, so they run on any ARM OpenWrt. `start.sh` picks the right one
(aarch64 on this router). Build them yourself from `netwd.c` if you prefer:

```sh
aarch64-linux-musl-gcc -static -Os -s -o netwd-aarch64 netwd.c
```

Install from the computer, in the folder that contains `netwd/`:

```sh
scp -O -r netwd root@192.168.31.1:/tmp/netwd
ssh root@192.168.31.1 "cd /tmp/netwd && sh install.sh"
ssh root@192.168.31.1 "logread | grep netwd"     # after a minute
```

`install.sh` copies the files to `/data/netwd`, adds a cron entry that restarts the
watchdog if it dies, enables cron, and adds `/data/netwd/` to `/etc/sysupgrade.conf` so
upgrades keep it. Test mode without any action: `/data/netwd/netwd-aarch64 -n -i 5`.

Remove:

```sh
sed -i '/netwd/d' /etc/crontabs/root; /etc/init.d/cron restart
killall netwd-aarch64 netwd-armv7; rm -rf /data/netwd; sed -i '\#/data/netwd/#d' /etc/sysupgrade.conf
```

## 10a. Optional: OpenWrt in both slots

We later also wrote OpenWrt into the second slot, replacing stock, so that a fallback boot also
lands in OpenWrt. **Trade-off:** the stock firmware is gone from the router (only your
xmir-patcher backup has it), and each slot keeps its own settings afterwards.
[`scripts/slotb.sh`](scripts/slotb.sh) does it from OpenWrt running in slot A: it checks the slot,
that mtd13 is free and the image checksum, saves the settings with `sysupgrade -b`, writes mtd13
with `ubiformat`, and puts the settings into the new slot's `rootfs_data` as `sysupgrade.tgz` so
they are restored on its first boot. The boot flags are not changed.

```sh
scp -O firmware/openwrt-qualcommax-ipq60xx-xiaomi_ax1800-squashfs-factory.ubi root@192.168.31.1:/tmp/factory.ubi
ssh root@192.168.31.1 "sh -s" < scripts/slotb.sh
```

If OpenWrt runs from slot B on your unit, the script stops; swap mtd12/mtd13 and `rootfs`/`rootfs_1` in it.

## 11. Rollback, upgrades, recovery

- **Back to stock:** the stock firmware is still in the other slot. Point the flag at it
  and reboot. In our case stock is in slot B:
  `fw_setenv flag_boot_rootfs 1; fw_setenv flag_last_success 1; reboot`.
  (Use `0` if your stock firmware is in slot A.)
- **Upgrades:** from a running OpenWrt use the port's `...-sysupgrade.bin`:
  `sysupgrade -v /tmp/<file>-sysupgrade.bin`. The port's `platform.sh` writes to the slot
  named in `ubi.mtd=` on the kernel command line, which is the one OpenWrt booted from,
  so the stock slot is not touched. Check `grep -o 'ubi.mtd=[^ ]*' /proc/cmdline` first.
  **Never run `sysupgrade` from a TFTP-booted initramfs**: it falls back to
  `flag_boot_rootfs` and can overwrite the stock slot.
- **Packages:** `kmod-*` packages from the official OpenWrt repository will not install,
  because this is a custom kernel. Do not enable stock auto-updates either.
- **If it does not boot:** U-Boot falls back to the other slot after several failed
  boots. If that does not happen, use the serial console on J3 (1.8 V, 115200 8N1), press
  space during the 3-second delay and set `flag_boot_rootfs` back by hand, or boot the
  port's initramfs over TFTP. See the port's
  [hardware.md](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800/blob/HEAD/docs/ax1800-rm1800/hardware.md).

## 12. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `no matching host key type found` | Stock Dropbear uses `ssh-rsa`. Add `-o HostKeyAlgorithms=+ssh-rsa`. |
| `Permission denied` on the stock firmware | After xmir-patcher the password is `root`. Not the web panel password. |
| Script stops right after the password, key or negotiation error | paramiko 5. Install `paramiko>=3.4,<4`. |
| Router "dead" after flashing, LED steady blue | Static IP on the Ethernet adapter, or Wi-Fi off (normal). Switch the adapter to DHCP and use a cable. |
| `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED` | Normal after flashing. `ssh-keygen -R 192.168.31.1`. |
| Wi-Fi disappears after changing the country | Check in **Network → Wireless** that both radios and networks are enabled and that the chosen channel is allowed in the new country (otherwise choose another channel or *auto*). `logread \| grep -iE 'hostapd\|ath11k'` shows the reason. |
| Backup errors for mtd18/mtd19 in xmir-patcher | Harmless: UBI volumes inside other partitions. |
| No internet on WAN, Wi-Fi and LAN fine | The ISP bound the old MAC. Register the new WAN MAC with the ISP or set the old one; see [docs/wan-fix.md](docs/wan-fix.md). |

## 13. Credits and license

- The OpenWrt port: [Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800](https://github.com/Alle4you/openwrt-xiaomi-ax3000-ra80-ax1800-rm1800) (GPL-2.0), based on [OpenWrt](https://openwrt.org).
- SSH and backup: [openwrt-xiaomi/xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher).
- This repository (guide, scripts, `netwd`): [MIT](LICENSE). No warranty of any kind.
- The images in `firmware/` are the port's own release files, GPL-2.0; source links are in [firmware/README.md](firmware/README.md).

## 14. Support the author

If this guide saved your router or your evening, you can support the author's open-source work:

**PrivatBank (Ukraine), IBAN:** `UA183052990000026209884907769` (UAH)

<img src="docs/img/donate-qr.png" width="200" alt="Donate QR code">

Contact the author through GitHub for other payment methods.

