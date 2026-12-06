# Raspberry Pi Zero 2 W に kali linux を載せ、Waveshare 1.3inch LCD HAT を搭載して、Wifiモニタ機を作成する

## 機材について

- [Raspberry Pi Zero 2 W](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/)
- [Waveshare 1.3inch LCD HAT](https://www.waveshare.com/1.3inch-lcd-hat.htm)
- microSDカード (16GB以上) : Zero 2 のシステムディスクとして使用する
- 有線LANアダプタ or PCと接続するUSBケーブル(OTG接続)

![Zero 2デバイス](zero2-device.jpeg)

## kali linux のインストール

- [https://www.kali.org/docs/arm/raspberry-pi-zero-2-w/](https://www.kali.org/docs/arm/raspberry-pi-zero-2-w/) を参照して、ディスクイメージを持ってきてインストールする
- 取得先は [https://www.kali.org/get-kali/#kali-arm](https://www.kali.org/get-kali/#kali-arm) から。
  - [https://kali.download/arm-images/kali-2026.3/kali-linux-2026.3-raspberry-pi-zero-2-w-armhf.img.xz](https://kali.download/arm-images/kali-2026.3/kali-linux-2026.3-raspberry-pi-zero-2-w-armhf.img.xz) を使用した。 (2026.12時点)
- モニタモードに切り替えるようにするためのファームウェアのパッチは、デフォルトで入っているようだ。
  - kernel は、6.12.34、それ以上上げるとパッチがサポートしてない？ (2026.12時点)

### ディスク上にスワップファイルを作成する

メインメモリのサイズは512MB なので、一応スワップファイルを作成し、有効化する。

```bash
sudo swapon --show
free -h
```

```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile

sudo swapon /swapfile

echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

free -h
```

### ローカルタイムをJSTにする (必要時)

```bash
sudo timedatectl set-timezone Asia/Tokyo
timedatectl status
```

### 日本語フォント(noto)を入れる (必要時)

日本語のSSIDを表示するため、日本語フォントを入れる。

```bash
sudo apt install fonts-noto-cjk fonts-noto-cjk-extra
```

### WiFiファームウェアのパッチ処理

#### パッケージリストの更新とカーネルヘッダーの準備

DKMS（ドライバの自動ビルド）に必要なカーネルヘッダーと、Nexmon関連パッケージをインストールする。

- [https://www.kali.org/docs/arm/raspberry-pi-zero-2-w/](https://www.kali.org/docs/arm/raspberry-pi-zero-2-w/)
- [https://www.kali.org/blog/raspberry-pi-wi-fi-glow-up/](https://www.kali.org/blog/raspberry-pi-wi-fi-glow-up/)

パッケージを最新に更新する(「sudo apt full-upgrade」を実行する)と、非常に時間がかかる。

```bash
sudo apt update
sudo apt full-upgrade
sudo apt install -y linux-headers-rpi-v7 linux-headers-rpi-v7l
sudo apt install -y brcmfmac-nexmon-dkms firmware-nexmon
```

64bit版イメージを使っている場合は linux-headers-rpi-v8 になる場合がある。
エラーが出る場合は、「sudo apt install -y kalipi-kernel-headers」または「sudo apt full-upgrade」を実行した後に再試行する。

## Kali Linux での SPI・GPIO 有効化

/boot/firmware/config.txt または /boot/config.txt を編集し、以下の行を有効化する

```text
dtparam=spi=on
```

/boot/firmware/config.txt または /boot/config.txt に [all] セクションの下などに以下を追記する

```text
dtoverlay=dwc2,dr_mode=otg
```

## キャプチャファイルの保管場所( /work/captures )を作成する

キャプチャファイルを作成するディレクトリ( /work/captures )を作成する

```bash
sudo mkdir -p /work/captures
sudo chmod a+rw /work/captures
```

## 必要なパッケージとPythonライブラリをインストールする

```bash
sudo apt update
sudo apt install -y python3-pip python3-dev python3-pil python3-numpy python3-rpi.gpio fonts-dejavu-core tcpdump tshark aircrack-ng python3-spidev
sudo pip3 install --break-system-packages luma.lcd
```

## usb0 に固定IPアドレスを割り当てる

[/etc/network/interfaces.d/usb0](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/etc/network/interface.d/usb0) を作成する

```text
allow-hotplug usb0
iface usb0 inet static
    address 10.55.0.1
    netmask 255.255.255.0
```

## 自動切り替えスクリプトの作成

[/usr/local/bin/usb-otg-switch.sh](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/usr/local/bin/usb-otg-switch.sh) を作成する

```bash
#!/bin/bash

# dwc2コントローラがデバイス(peripheral)モードで動作しているか確認
UDC_STATE=$(cat /sys/class/udc/*/state 2>/dev/null)
ROLE_FILE=$(find /sys/devices/platform/soc/*.usb -name "mode" 2>/dev/null | head -n 1)
CURRENT_MODE=$(cat "$ROLE_FILE" 2>/dev/null)

if [ "$CURRENT_MODE" = "peripheral" ] || [ "$UDC_STATE" = "configured" ] || [ "$UDC_STATE" = "not attached" ]; then
    # ホスト機器(OTGケーブル)が繋がっていない場合、g_etherをロードしてPC接続に備える
    if ! lsmod | grep -q "^g_ether"; then
        modprobe g_ether
        sleep 1
        ifup usb0 2>/dev/null || ip addr add 10.55.0.1/24 dev usb0 2>/dev/null
        ip link set usb0 up 2>/dev/null
    fi
else
    # ホストモード(OTG変換アダプタ/USB-LAN接続)に切り替わったらg_etherを外す
    if lsmod | grep -q "^g_ether"; then
        ip link set usb0 down 2>/dev/null
        modprobe -r g_ether 2>/dev/null
    fi
fi
```

## 自動切り替えスクリプトの実行権限の変更

```bash
sudo chmod +x /usr/local/bin/usb-otg-switch.sh
```

## udev ルールの作成（ケーブル挿抜時の自動検知）

[/etc/udev/rules.d/99-usb-otg.rules](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/etc/udev/rules.d/99-usb-otg.rules) を作成する

```text
SUBSYSTEM=="usb_role", ACTION=="change", RUN+="/usr/local/bin/usb-otg-switch.sh"
ACTION=="change", SUBSYSTEM=="udc", RUN+="/usr/local/bin/usb-otg-switch.sh"
```

## udev ルールの再読み込み

```bash
sudo udevadm control --reload-rules
```

## 起動時の初期判定サービス（systemd）の追加

[/etc/systemd/system/usb-otg-init.service](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/etc/systemd/usb-otg-init.service) を作成する

```text
[Unit]
Description=Initialize USB OTG Mode (Host or Gadget)
After=network.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/usb-otg-switch.sh

[Install]
WantedBy=multi-user.target
```

## 有線LANを維持しつつ NetworkManager の Wi-Fi スキャンを完全に止める

[/etc/NetworkManager/conf.d/unmanaged-wifi.conf](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/etc/NetworkManager/conf.d/unmanaged-wifi.conf) を作成する

```text
[keyfile]
unmanaged-devices=interface-name:wlan0;interface-name:wlan0mon
```

## NetworkManager に設定を反映させる

```bash
sudo systemctl restart NetworkManager
```

## nexutil の取得とコンパイル

nexutil がインストールされていない場合は、リポジトリからソースコードを取得してコンパイル、インストールする。

```bash
cd /tmp
git clone --depth 1 https://github.com/seemoo-lab/nexmon
cd nexmon/utilities/nexutil
make
sudo make install
```

### コンパイルエラーが出た場合の対処

nexutil をコンパイルしたときに次のようなエラーが出ることがある。

```text
In file included from ./include/bcmtlv.h:23,
 from ./include/bcmutils.h:24,
 from bcmutils.c:20:
./include/typedefs.h:205:41: error: ‘bool’ cannot be defined via ‘typedef’
 205 | typedef /* @abstract@ */ unsigned char bool;
 | ^~~~
./include/typedefs.h:205:41: note: ‘bool’ is a keyword with ‘-std=c23’ onwards
./include/typedefs.h:205:1: warning: useless type name in empty declaration
 205 | typedef /* @abstract@ */ unsigned char bool;
 | ^~~~~~~
In file included from bcmwifi_channels.c:22:
./include/typedefs.h:205:41: error: ‘bool’ cannot be defined via ‘typedef’
 205 | typedef /* @abstract@ */ unsigned char bool;
 | ^~~~
./include/typedefs.h:205:41: note: ‘bool’ is a keyword with ‘-std=c23’ onwards
./include/typedefs.h:205:1: warning: useless type name in empty declaration
 205 | typedef /* @abstract@ */ unsigned char bool;
 | ^~~~~~~
make: *** [Makefile:19: nexutil] Error 1
```

上記のようなコンパイルエラーが出た場合、typedefs.h の 205行目（typedef ... bool;）をコメントアウトし、standard bool ヘッダを先頭に読み込ませてコンパイルする

```bash
sed -i '205s/^/\/\/ /' ./include/typedefs.h
```

```bash
make
sudo make install
```

もし make 実行時に別のファイルで「bool が未定義（unknown type name 'bool'）」というエラーが出た場合は、typedefs.h の 205行目に #include <stdbool.h> を入れればビルドができるはず。その場合は、以下を実行する。

```bash
sed -i '205s|.*|#include <stdbool.h>|' ./include/typedefs.h
make
sudo make install
```

#### インストール確認とモニターモードの受信テスト

sudo make install が通ったら、そのまま以下のテストを実行してパケットが流れるか確認する。

#### nexutilのインストール確認

```bash
which nexutil
```

#### ドライバをリセット

```bash
sudo modprobe -r brcmfmac
sleep 1
sudo modprobe brcmfmac
sleep 2
```

#### NetworkManager の干渉を止め、wlan0 を UP にして nexutil でモニター化

```bash
sudo nmcli device set wlan0 managed no
sudo systemctl stop wpa_supplicant
sudo ip link set wlan0 up
sudo nexutil -Iwlan0 -m2
```

#### 6ch（または 1ch / 11ch）でパケット受信テスト

```bash
sudo iw dev wlan0 set channel 6
sudo tcpdump -i wlan0 -c 10 -e
```

## システム再起動

```bash
sudo systemctl daemon-reload
sudo systemctl enable usb-otg-init.service
sudo reboot
```

## パケットキャプチャ制御スクリプト(/home/kali/cap_hat.py)の作成

パケットキャプチャ制御スクリプト([cap_hat.py](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/cap_hat.py)) を /home/kali に置く

## 手動でスクリプトの動作をテストする

[/home/kali/cap_hat.py](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/cap_hat.py) を手動で立ち上げ、画面表示およびスクリプトの動作を確認する。

## パケットキャプチャ制御スクリプトを電源投入時に自動起動する設定 (systemd)

[/etc/systemd/system/cap-hat.service](https://raw.githubusercontent.com/MRSa/GokigenOSDN_documents/refs/heads/main/miscellaneous/zero2w_wificapture/etc/systemd/cap-hat.service) を作成する

```text
[Unit]
Description=LCD HAT Wi-Fi Packet Capture Controller
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /home/kali/cap_hat.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

## サービスの有効化

```bash
sudo systemctl daemon-reload
sudo systemctl enable cap-hat.service
reboot
```

## キーの操作

- ジョイスティック左右 : チャンネルの切り替え (ALL / 1ch 〜 14ch)
- ジョイスティック上下 : キャプチャ対象のSSIDを選択
- KEY1 : キャプチャ開始 / 停止
- KEY2 : SSIDを10秒間スキャン (全チャンネル)
- KEY3 : 安全シャットダウン(2秒長押し)

## キャプチャファイルの保管場所

```text
/work/captures
```

## 典型的ユースケース

1. ユニットを起動する
2. KEY2 を押して、SSIDをスキャン
3. ジョイスティック上下で、キャプチャしたいSSIDを選ぶ
4. KEY1 を押してキャプチャ開始
5. WiFi接続を行い、操作する
6. KEY1 を押してキャプチャ終了
7. キャプチャしたファイルをPCに転送する
8. PC上でWireShark等を使い、パケットを観察する

以上
