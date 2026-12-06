# Raspberry Pi Zero 2 W をパケットキャプチャ機にする

![Zero 2デバイス](zero2-device.jpeg)

## 概要

デジタルカメラとWi-Fi通信を行うアプリが正常に動作しているか、通信内容を確認するためのツールです。
[Raspberry Pi Zero 2 W](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/) に [Waveshare 1.3inch LCD HAT](https://www.waveshare.com/1.3inch-lcd-hat.htm) を装着して動かします。
Wi-Fiパケットのキャプチャおよびそのファイル作成に特化し、実際の確認は開発PC上のツールにキャプチャファイルを転送して行う想定です。
そのため、USBの有線LANアダプタに割り振られたIPアドレスを画面表示しています。
USBで直接PCにつなぐモード(OTGモード)も設定しており、有線LANがない場合は、OTGモードのIPアドレスも表示します。

MacやLinuxは標準で認識しますが、Windows（Windows 11/10）では、公式ツール [rpi-usb-gadget-driver-setup.exe](https://github.com/raspberrypi/rpi-usb-gadget/releases) をダウンロードしてインストールする必要があるそうです。

接続とログイン: Zero 2 W の USB（データ用）ポート とPCをケーブル（このケーブル1本で給電も同時に行われます）でつなぎ、PCのターミナルから以下でSSH接続します。

```bash
ssh ユーザー名@(画面に表示されているIPアドレス)
```

## Pi Zero 2W のセットアップ

詳しくは、[Pi Zero 2 Wの設定](https://github.com/MRSa/GokigenOSDN_documents/blob/main/miscellaneous/zero2w_wificapture/Raspberry%20PiZero2W-WiFiCaptureUnit.md)ページを確認してください。
