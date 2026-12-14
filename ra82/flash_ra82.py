#!/usr/bin/env python3
"""
flash_ra82.py — повний бекап + встановлення OpenWrt у НЕАКТИВНИЙ слот
Xiaomi Mesh System AX3000 (RA82, міжнародна версія RA80, IPQ5018)
зі стокової прошивки, з наявним root по SSH (після xmir-patcher).

Зроблено на основі flash_openwrt.py v3 для AX1800, з додатковими перевірками,
бо RA82 ще ніхто публічно не прошивав цим портом:
  * модель RA82/RA80;
  * secure boot (якщо увімкнений, прошивка не завантажиться -> СТОП);
  * у стоковому ядрі має бути конфігурація config@mp02.1 (як у RA80);
  * слоти rootfs / rootfs_1 шукаються за іменем, однакового розміру;
  * ПОВНИЙ бекап усіх mtd з перевіркою розміру.

Без --yes: лише перевірки й бекап, у флеш нічого не пишеться.
З --yes: перед записом треба вручну ввести ім'я цільового mtd.

Залежність: pip install paramiko
"""
import argparse, getpass, hashlib, os, re, sys

try:
    import paramiko
except ImportError:
    sys.exit("Встановіть залежність: pip install paramiko")

REMOTE_IMG = "/tmp/openwrt_factory.ubi"
MODELS = ("RA82", "RA80")
CRITICAL = ["0:ART", "bdata", "0:APPSBLENV"]
SLOTS = {"rootfs": "0", "rootfs_1": "1"}          # ім'я слота -> значення прапорця
FIT_CONFIG = b"config@mp02.1"                      # конфігурація, яку містить образ OpenWrt
SKIP_BACKUP = {"data"}                             # змонтований стоком, читається з overlay


def die(msg):
    sys.exit(f"\n[СТОП] {msg}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def connect(host, user, password, timeout=15):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username=user, password=password, timeout=timeout,
              look_for_keys=False, allow_agent=False)
    return c


def run(ssh, cmd, check=True, quiet=False):
    if not quiet:
        print(f"  $ {cmd}")
    _, out, err = ssh.exec_command(cmd)
    o = out.read().decode(errors="replace")
    e = err.read().decode(errors="replace")
    rc = out.channel.recv_exit_status()
    if o.strip() and not quiet:
        print("   ", o.strip().replace("\n", "\n    "))
    if e.strip() and not quiet:
        print("   !", e.strip().replace("\n", "\n    !"))
    if check and rc != 0:
        die(f"команда завершилась з кодом {rc}: {cmd}")
    return o, rc


def fetch_to_file(ssh, cmd, local_path):
    _, out, err = ssh.exec_command(cmd)
    h = hashlib.sha256()
    n = 0
    with open(local_path, "wb") as f:
        while True:
            chunk = out.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            n += len(chunk)
    rc = out.channel.recv_exit_status()
    return n, h.hexdigest(), rc


def remote_sha256(ssh, path):
    _, out, _ = ssh.exec_command(f"cat {path}")
    h = hashlib.sha256()
    for chunk in iter(lambda: out.read(1 << 16), b""):
        h.update(chunk)
    if out.channel.recv_exit_status() != 0:
        die(f"не вдалося прочитати {path} з роутера")
    return h.hexdigest()


def upload(ssh, local_path, remote_path):
    stdin, out, err = ssh.exec_command(f"cat > {remote_path}")
    with open(local_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            stdin.write(chunk)
    stdin.channel.shutdown_write()
    if out.channel.recv_exit_status() != 0:
        die(f"не вдалося записати {remote_path}: {err.read().decode(errors='replace')}")


def nvram_get(ssh, key):
    o, _ = run(ssh, f"nvram get {key}", check=False, quiet=True)
    return o.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="192.168.31.1")
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", help="якщо не вказано, буде запитано без показу на екрані")
    ap.add_argument("--image", required=True, help="локальний *-squashfs-factory.ubi")
    ap.add_argument("--sha256", required=True, help="сума з SHA256SUMS (можна весь рядок)")
    ap.add_argument("--backup-dir", default="./ra82-backup")
    ap.add_argument("--yes", action="store_true", help="дійсно писати у флеш")
    a = ap.parse_args()

    expected = a.sha256.strip().split()[0].lower()
    if not os.path.isfile(a.image):
        die(f"файл образу не знайдено: {a.image}")
    if not a.image.endswith("xiaomi_ax3000-squashfs-factory.ubi"):
        die("потрібен саме *xiaomi_ax3000-squashfs-factory.ubi (не sysupgrade, не initramfs, не AX1800)")
    local_sum = sha256_file(a.image)
    if local_sum != expected:
        die(f"sha256 не збігається!\n  файл:      {local_sum}\n  очікувано: {expected}")
    img_size = os.path.getsize(a.image)
    print(f"[ok] sha256 образу: {local_sum}")

    password = a.password or getpass.getpass(f"Пароль {a.user}@{a.host}: ")
    print(f"[*] З'єднуюсь з {a.host} ...")
    ssh = connect(a.host, a.user, password)
    try:
        # --- 1. Модель ---
        model, _ = run(ssh, "cat /proc/xiaoqiang/model 2>/dev/null", check=False)
        model = model.strip()
        if model not in MODELS:
            die(f"модель '{model}', очікувалась RA82 (або RA80)")
        print(f"[ok] модель {model}")
        run(ssh, "uname -a; cat /usr/share/xiaoqiang/xiaoqiang_version 2>/dev/null | head -5", check=False)

        # --- 2. Secure boot ---
        sec, rc = run(ssh, "cat /sys/devices/system/qfprom/qfprom0/authenticate 2>/dev/null", check=False)
        sec = sec.strip()
        if sec == "1":
            die("на цьому роутері УВІМКНЕНИЙ secure boot: непідписаний OpenWrt не завантажиться. "
                "Нічого не записано. Цей роутер так не прошити.")
        elif sec == "0":
            print("[ok] secure boot вимкнений (qfprom authenticate = 0)")
        else:
            print("[!] Не вдалося прочитати стан secure boot. Перевірка лише через UART "
                  "(у U-Boot: is_sec_boot_enabled). Ризик вищий.")
            if a.yes:
                t = input("    Продовжити без цієї перевірки? Введіть 'так': ").strip().lower()
                if t != "так":
                    die("зупинено, нічого не записано")

        # --- 3. Таблиця розділів ---
        mtd_table, _ = run(ssh, "cat /proc/mtd")
        name2dev, dev2size = {}, {}
        for line in mtd_table.splitlines()[1:]:
            parts = line.split(None, 3)
            if len(parts) == 4:
                dev = parts[0].rstrip(":")
                name2dev[parts[3].strip().strip('"')] = dev
                dev2size[dev] = int(parts[1], 16)
        for p in CRITICAL + list(SLOTS):
            if p not in name2dev:
                die(f"не знайдено розділ '{p}' у /proc/mtd — розмітка не як у RA80")
        sa, sb = name2dev["rootfs"], name2dev["rootfs_1"]
        if dev2size[sa] != dev2size[sb] or dev2size[sa] < img_size:
            die(f"розміри слотів дивні: rootfs {dev2size[sa]}, rootfs_1 {dev2size[sb]}, образ {img_size}")
        if (sa, sb) != ("mtd18", "mtd19"):
            print(f"[!] слоти {sa}/{sb}, а на RA80 були mtd18/mtd19. Працюю за іменами.")
        print(f"[ok] rootfs={sa}, rootfs_1={sb}, по {dev2size[sa] // 1048576} МіБ; ART/bdata/env на місці")

        # --- 4. Стокове ядро має містити ту саму конфігурацію плати ---
        if "kernel" in name2dev:
            kdev = name2dev["kernel"]
            _, out, _ = ssh.exec_command(f"cat /dev/{kdev}")
            blob = out.read()
            out.channel.recv_exit_status()
            cfgs = sorted(set(re.findall(rb"config@[\w.\-]+", blob)))
            print("    конфігурації в стоковому ядрі:", b", ".join(cfgs).decode() or "(не знайдено)")
            if FIT_CONFIG not in cfgs:
                die(f"у стоковому ядрі немає {FIT_CONFIG.decode()} — плата може відрізнятися від RA80. "
                    "Нічого не записано. Надішліть цей вивід в обговорення.")
            print(f"[ok] стоковий U-Boot вантажить {FIT_CONFIG.decode()}, як і на RA80")
        else:
            print("[!] том 'kernel' не видно як mtd — перевірку конфігурації пропущено")

        # --- 5. Активний слот ---
        cmdline, _ = run(ssh, "cat /proc/cmdline")
        active = None
        for arg in cmdline.split():
            if arg.startswith("ubi.mtd="):
                active = arg.split("=", 1)[1]
        flag = nvram_get(ssh, "flag_boot_rootfs")
        if active not in SLOTS:
            die(f"не вдалося визначити активний слот з cmdline (ubi.mtd={active})")
        if SLOTS[active] != flag:
            die(f"cmdline каже '{active}', а flag_boot_rootfs='{flag}' — не збігаються")
        target = "rootfs" if active == "rootfs_1" else "rootfs_1"
        tdev, tidx = name2dev[target], SLOTS[target]
        if target in CRITICAL or tdev in (name2dev["0:ART"], name2dev["bdata"], name2dev["0:APPSBLENV"]):
            die("внутрішня помилка вибору цілі")
        print(f"[ok] сток працює з {active} ({name2dev[active]}), flag_boot_rootfs={flag}")
        print(f"[*] ЦІЛЬ: {target} (/dev/{tdev}), прапорці будуть = {tidx}")
        if target == "rootfs_1":
            print("[!] Сток у слоті A. OpenWrt піде у слот B. УВАГА: майбутній sysupgrade цього порту\n"
                  "    завжди пише слот A, тобто тоді затре сток. Перше встановлення сток не чіпає.")

        # --- 6. Ціль не підключена до UBI ---
        attached, _ = run(ssh, "cat /sys/class/ubi/ubi*/mtd_num 2>/dev/null", check=False)
        if tdev[3:] in attached.split():
            die(f"/dev/{tdev} зараз підключений як UBI — писати не можна")
        print(f"[ok] /dev/{tdev} не використовується")
        run(ssh, "which ubiformat", check=True)

        # --- 7. Повний бекап (лише читання) ---
        os.makedirs(a.backup_dir, exist_ok=True)
        print(f"[*] Повний бекап у {a.backup_dir} (≈140 МБ, кілька хвилин) ...")
        sums = []
        for name, dev in sorted(name2dev.items(), key=lambda x: int(x[1][3:])):
            if name in SKIP_BACKUP:
                continue
            fn = os.path.join(a.backup_dir, f"{dev}_{name.replace(':', '_')}.bin")
            n, s, rc = fetch_to_file(ssh, f"cat /dev/{dev}", fn)
            ok = rc == 0 and n == dev2size[dev]
            if not ok and name in CRITICAL + list(SLOTS):
                die(f"бекап {name}: {n} байт з {dev2size[dev]} (rc={rc})")
            sums.append(f"{s}  {os.path.basename(fn)}")
            print(f"    {name:14s} {dev:6s} {n:>10d} байт  {'ok' if ok else 'НЕПОВНИЙ (не критично)'}")
        with open(os.path.join(a.backup_dir, "nvram_show.txt"), "w", encoding="utf-8") as f:
            f.write(run(ssh, "nvram show", check=False, quiet=True)[0])
        with open(os.path.join(a.backup_dir, "proc_mtd.txt"), "w", encoding="utf-8") as f:
            f.write(mtd_table)
        with open(os.path.join(a.backup_dir, "SHA256SUMS"), "w") as f:
            f.write("\n".join(sums) + "\n")
        print("[ok] Бекап готовий. Скопіюйте теку ще кудись (флешка). НЕ публікуйте: там MAC, серійник, паролі.")

        flags = {
            "uart_en": "1", "boot_wait": "on", "bootdelay": "3",
            "flag_boot_rootfs": tidx, "flag_last_success": tidx, "flag_boot_success": "1",
            "flag_ota_reboot": "0", "flag_try_sys1_failed": "0", "flag_try_sys2_failed": "0",
        }
        print("\n[ПЛАН]")
        print(f"  ubiformat /dev/{tdev} -f {REMOTE_IMG} -y")
        for k, v in flags.items():
            print(f"  nvram set {k}={v}")
        print("  nvram commit")
        print(f"  Сток у {active} ({name2dev[active]}) НЕ чіпається.")

        if not a.yes:
            print("\n[OK, СУХИЙ ПРОГІН] Нічого не записано. Для запису додайте --yes.")
            return

        typed = input(f"\nДля запису введіть точно '{tdev}': ").strip()
        if typed != tdev:
            die("підтвердження не збіглося, нічого не записано")

        print("[*] Копіюю образ на роутер ...")
        upload(ssh, a.image, REMOTE_IMG)
        if remote_sha256(ssh, REMOTE_IMG) != local_sum:
            die("sha256 образу на роутері не збігається, нічого не записано")
        print("[ok] sha256 на роутері збігається")

        run(ssh, f"ubiformat /dev/{tdev} -f {REMOTE_IMG} -y")
        for k, v in flags.items():
            run(ssh, f"nvram set {k}={v}")
        run(ssh, "nvram commit")
        for k, v in flags.items():
            got = nvram_get(ssh, k)
            if got != v:
                die(f"{k}={got}, очікувалось {v}. НЕ перезавантажуйте, напишіть про це.")
        print(f"\n[OK] OpenWrt записано в {target} (/dev/{tdev}), прапорці перевірено.")
        print("     Тепер: ssh root@192.168.31.1 reboot   (і чекайте 2-3 хвилини)")
        print(f"     Якщо OpenWrt не підніметься, U-Boot сам повернеться на сток ({active}) після кількох спроб.")
    finally:
        ssh.close()


if __name__ == "__main__":
    main()
