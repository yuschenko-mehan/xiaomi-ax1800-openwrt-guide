# No internet on WAN after flashing / Немає інтернету на WAN після прошивки

**EN.** On our router Wi-Fi and LAN worked, but the WAN port got no address from the ISP.
The cause was the **MAC address**: the ISP had bound the connection to the MAC the stock firmware
used on WAN, and OpenWrt on this port presents a different one. **What fixed it: the ISP registered
the router's new WAN MAC.** Check in this order:

1. See what OpenWrt uses: `ip link show wan` (the `link/ether` value) and `ifstatus wan | grep -A2 '"address"'`.
2. Call the ISP and give them that MAC, **or** make WAN use the old one (the one your stock
   firmware or xmir-patcher showed; it is also in your `bdata` backup):
   ```sh
   uci set network.wandev=device
   uci set network.wandev.name='wan'
   uci set network.wandev.macaddr='XX:XX:XX:XX:XX:XX'
   uci commit network; /etc/init.d/network restart
   ```
3. Old ISP equipment with fixed 100 Mbit/s full duplex can also break the link. Check
   `cat /sys/class/net/wan/speed /sys/class/net/wan/duplex`; if it says `100` and `half`:
   ```sh
   uci set network.wandev=device
   uci set network.wandev.name='wan'
   uci set network.wandev.autoneg='0'
   uci set network.wandev.speed='100'
   uci set network.wandev.duplex='full'
   uci commit network; /etc/init.d/network restart
   ```
4. Undo everything: `uci delete network.wandev; uci commit network; /etc/init.d/network restart`.
5. Logs: `logread | grep -iE 'udhcpc|wan|nss-dp' | tail -n 30`.

**UA.** У нас Wi-Fi і LAN працювали, а порт WAN не отримував адресу від провайдера. Причина була
в **MAC-адресі**: провайдер прив'язав підключення до MAC, який стокова прошивка використовувала на
WAN, а OpenWrt у цьому порту показує інший. **Що допомогло: провайдер зареєстрував новий MAC WAN
роутера.** Перевіряйте по черзі:

1. Який MAC використовує OpenWrt: `ip link show wan` (значення `link/ether`) і `ifstatus wan | grep -A2 '"address"'`.
2. Подзвоніть провайдеру й продиктуйте цей MAC, **або** поставте на WAN старий (той, що показували
   сток чи xmir-patcher; він також є у вашому бекапі `bdata`) командами з пункту 2 вище.
3. Старе обладнання провайдера з жорсткими 100 Мбіт/с повний дуплекс теж може ламати зв'язок.
   Якщо `cat /sys/class/net/wan/speed /sys/class/net/wan/duplex` показує `100` і `half`,
   виконайте команди з пункту 3 вище.
4. Відкат усього: `uci delete network.wandev; uci commit network; /etc/init.d/network restart`.
5. Логи: `logread | grep -iE 'udhcpc|wan|nss-dp' | tail -n 30`.
