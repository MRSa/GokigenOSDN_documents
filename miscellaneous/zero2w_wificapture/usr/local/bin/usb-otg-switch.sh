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
    # ホストモード(OTG変換アダプタ/USB-LAN接続)に切り替わったらusb0のIPを消してg_etherを外す
    if lsmod | grep -q "^g_ether"; then
        ip addr flush dev usb0 2>/dev/null
        ip link set usb0 down 2>/dev/null
        modprobe -r g_ether 2>/dev/null
    fi
fi

