#!/usr/bin/env python3
import os
import re
import time
import signal
import shutil
import subprocess
from datetime import datetime
import RPi.GPIO as GPIO
from luma.core.interface.serial import spi
from luma.lcd.device import st7789
from PIL import Image, ImageDraw, ImageFont

# --- Waveshare 1.3inch LCD HAT ピン定義 (BCM) ---
LCD_DC = 25
LCD_RST = 27
LCD_BL = 24

KEY_UP = 6
KEY_DOWN = 19
KEY_LEFT = 5
KEY_RIGHT = 26
KEY_PRESS = 13
KEY1 = 21
KEY2 = 20
KEY3 = 16

BUTTONS = [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_PRESS, KEY1, KEY2, KEY3]

# --- チャンネル・状態管理 ---
CHANNELS = list(range(0, 15))  # 0 = ALL (Hop), 1-14 = 各ch
ch_idx = 6  # 初期値は 6ch

is_capturing = False
cap_proc = None
raw_temp_file = "/tmp/cap_raw.pcap"
final_file = ""
hop_timer = 0
hop_idx = 1

ap_list = [{"ssid": "[ALL in CH]", "bssid": None, "rssi": None, "ch": None}]
ap_cursor = 0
ITEMS_PER_PAGE = 5

ap_list = [{"ssid": "[ALL in CH]", "bssid": None}]
CAPTURE_DIR = "/work/captures"  # キャプチャファイル保存ディレクトリ
IFACE = "wlan0"
SCAN_DURATION = 10  # SSIDスキャン時間(秒)


# --- GPIO & LCD 初期化 ---
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
for btn in BUTTONS:
    GPIO.setup(btn, GPIO.IN, pull_up_down=GPIO.PUD_UP)

serial = spi(port=0, device=0, gpio_DC=LCD_DC, gpio_RST=LCD_RST, gpio_LIGHT=LCD_BL, bus_speed_hz=32000000)
device = st7789(serial, width=240, height=240, rotate=0)
device.backlight(True)


JP_FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
#JP_FONT = "/usr/share/fonts/opentype/mplus/Mplus1-Medium.otf"
EN_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
EN_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

font_lg = ImageFont.truetype(EN_FONT_BOLD, 21)
font_md = ImageFont.truetype(JP_FONT if os.path.exists(JP_FONT) else EN_FONT, 14)
font_sm = ImageFont.truetype(JP_FONT if os.path.exists(JP_FONT) else EN_FONT, 13)


def run_cmd(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

def get_wired_ip():
    """有線LANアダプタ(eth*, enx*)を最優先し、なければusb0のIPv4アドレスを返す"""
    eth_ip = None
    usb_ip = None
    try:
        res = run_cmd(["ip", "-4", "-o", "addr", "show"])
        for line in res.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 4:
                ifname = parts[1]
                ip_addr = parts[3].split("/")[0]
                if ifname == "lo" or ifname.startswith("wlan"):
                    continue
                if ifname.startswith(("eth", "enx")):
                    eth_ip = ip_addr
                elif ifname.startswith("usb"):
                    usb_ip = ip_addr
    except Exception:
        pass

    if eth_ip:
        return eth_ip
    if usb_ip:
        return usb_ip
    return "No LAN"

def setup_monitor_mode():
    draw_main("SETUP", "Starting Monitor...", "yellow")
    os.makedirs(CAPTURE_DIR, exist_ok=True)
    run_cmd(["iw", "reg", "set", "JP"])
    run_cmd(["nmcli", "device", "set", IFACE, "managed", "no"])
    run_cmd(["systemctl", "stop", "wpa_supplicant"])
    time.sleep(0.5)

    run_cmd(["ip", "link", "set", IFACE, "up"])
    time.sleep(0.5)
    run_cmd(["nexutil", f"-I{IFACE}", "-m2"])
    time.sleep(1)


def set_channel(ch):
    if ch > 0:
        run_cmd(["iw", "dev", IFACE, "set", "channel", str(ch)])


def get_file_count():
    if not os.path.exists(CAPTURE_DIR):
        return 0
    return len([f for f in os.listdir(CAPTURE_DIR) if f.endswith(".pcap")])

def get_free_space_gb():
    """保存先ドライブの空き容量(GB)を取得"""
    try:
        target_dir = CAPTURE_DIR if os.path.exists(CAPTURE_DIR) else "/"
        total, used, free = shutil.disk_usage(target_dir)
        return f"{free / (1024**3):.1f}GB"
    except Exception:
        return "?GB"

def get_rec_stats(start_time):
    """録画中の経過時間とファイルサイズを取得"""
    elapsed = int(time.time() - start_time)
    mins, secs = divmod(elapsed, 60)
    size_mb = 0.0
    if os.path.exists(raw_temp_file):
        size_mb = os.path.getsize(raw_temp_file) / (1024 * 1024)
    return f"{mins:02d}:{secs:02d} ({size_mb:.1f}MB)"

def sanitize_filename(name):
    clean = re.sub(r'[^a-zA-Z0-9_-]', '_', name)
    return clean[:16] if clean else "ssid"


def decode_hex_ssid(hex_str):
    """tsharkが出力する16進数SSIDを文字列にデコードする"""
    hex_str = hex_str.strip()
    if not hex_str:
        return "<Hidden>"
    try:
        return bytes.fromhex(hex_str).decode("utf-8", errors="replace")
    except ValueError:
        return hex_str

def scan_aps_on_current_ch():
    orig_ch = CHANNELS[ch_idx]
    base = [{"ssid": "[ALL in CH]", "bssid": None, "rssi": None, "ch": None}]

    scan_raw = "/tmp/scan_raw.pcap"
    scan_wifi = "/tmp/scan_wifi.pcap"
    for f in (scan_raw, scan_wifi):
        if os.path.exists(f):
            os.remove(f)

    # 選択中のチャンネルに関わらず、常に全チャンネル(1〜14ch)を巡回スキャンする
    proc = subprocess.Popen(
        ["tcpdump", "-i", IFACE, "-w", scan_raw],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    hop_chs = list(range(1, 15))
    end_time = time.time() + SCAN_DURATION
    idx = 0
    while time.time() < end_time:
        set_channel(hop_chs[idx])
        idx = (idx + 1) % len(hop_chs)
        time.sleep(0.2)  # 0.2秒ごとに全14chを高速巡回

    proc.send_signal(signal.SIGINT)
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()

    # スキャン終了後、元のチャンネル設定に戻す
    if orig_ch > 0:
        set_channel(orig_ch)

    if not os.path.exists(scan_raw):
        return base

    run_cmd(["editcap", "-T", "ieee-802-11-radiotap", scan_raw, scan_wifi])
    cmd = [
        "tshark", "-r", scan_wifi,
        "-Y", "wlan.fc.type_subtype == 8",
        "-T", "fields", "-E", "separator=\t",
        "-e", "wlan.bssid", "-e", "wlan.ssid",
        "-e", "wlan_radio.signal_dbm", "-e", "radiotap.dbm_antsignal",
        "-e", "wlan.ds.current_channel", "-e", "wlan_radio.channel"
    ]
    res = run_cmd(cmd)
    ap_dict = {}

    for line in res.stdout.splitlines():
        parts = line.split("\t")
        if not parts or not parts[0]:
            continue
        bssid = parts[0].strip().lower()
        if not bssid:
            continue

        raw_ssid = parts[1] if len(parts) > 1 else ""
        ssid = decode_hex_ssid(raw_ssid)

        rssi_str = ""
        if len(parts) > 2 and parts[2].strip():
            rssi_str = parts[2].strip().split(",")[0]
        elif len(parts) > 3 and parts[3].strip():
            rssi_str = parts[3].strip().split(",")[0]

        try:
            rssi_val = int(float(rssi_str))
        except ValueError:
            rssi_val = -999

        # ビーコン内の正規チャンネル(wlan.ds.current_channel)を最優先で取得
        ds_ch = parts[4].strip().split(",")[0] if len(parts) > 4 and parts[4].strip() else ""
        rad_ch = parts[5].strip().split(",")[0] if len(parts) > 5 and parts[5].strip() else ""
        ap_ch = ds_ch if ds_ch.isdigit() else (rad_ch if rad_ch.isdigit() else "")

        if bssid not in ap_dict:
            ap_dict[bssid] = {"ssid": ssid, "bssid": bssid, "rssi": rssi_val, "ch": ap_ch}
        else:
            if rssi_val > ap_dict[bssid]["rssi"]:
                ap_dict[bssid]["rssi"] = rssi_val
            if ap_dict[bssid]["ssid"] == "<Hidden>" and ssid != "<Hidden>":
                ap_dict[bssid]["ssid"] = ssid
            if ap_ch and not ap_dict[bssid]["ch"]:
                ap_dict[bssid]["ch"] = ap_ch

    sorted_aps = sorted(ap_dict.values(), key=lambda x: x["rssi"], reverse=True)
    return base + sorted_aps

def draw_main(state_text, sub_text="", color="white"):
    img = Image.new("RGB", (240, 240), "black")
    draw = ImageDraw.Draw(img)

    # 1行目ヘッダー：IPアドレス（左） & チャンネル（右）
    wired_ip = get_wired_ip()
    ch = CHANNELS[ch_idx]
    ch_str = "ALL" if ch == 0 else f"{ch}ch"

    draw.rectangle((0, 0, 240, 28), fill=(30, 30, 65))
    ip_color = "lightgreen" if wired_ip != "No LAN" else "gray"
    draw.text((6, 6), f"IP:{wired_ip}", font=font_md, fill=ip_color)
    draw.text((178, 6), f"CH:{ch_str}", font=font_md, fill="cyan")

    # 2行目：ステータス（左） & ファイル数・空き容量（右2段）
    draw.text((8, 32), state_text, font=font_lg, fill=color)
    draw.text((152, 31), f"Files:{get_file_count()}", font=font_sm, fill="lightgray")
    draw.text((152, 46), f"Free :{get_free_space_gb()}", font=font_sm, fill="lightblue")

    # 3行目：サブ情報（録画中は経過時間とMBサイズを表示）
    if sub_text:
        draw.text((8, 60), sub_text[:34], font=font_sm, fill="yellow")

    # AP（SSID）リスト & ページ送り表示エリア
    draw.line((0, 79, 240, 79), fill=(80, 80, 80))

    total_items = len(ap_list)
    total_pages = (total_items - 1) // ITEMS_PER_PAGE + 1
    current_page = ap_cursor // ITEMS_PER_PAGE
    start_idx = current_page * ITEMS_PER_PAGE
    end_idx = min(start_idx + ITEMS_PER_PAGE, total_items)

    found_cnt = total_items - 1
    draw.text((8, 82), f"Target ({found_cnt} APs)", font=font_sm, fill="lightblue")
    draw.text((165, 82), f"Page {current_page + 1}/{total_pages}", font=font_sm, fill="lightblue")

    for row, idx in enumerate(range(start_idx, end_idx)):
        item = ap_list[idx]
        y_pos = 101 + row * 18
        is_selected = (idx == ap_cursor)

        if is_selected:
            draw.rectangle((4, y_pos - 1, 236, y_pos + 16), fill=(0, 90, 140))

        prefix = ">" if is_selected else " "
        ssid_disp = item["ssid"]

        if item["bssid"]:
            rssi = item.get("rssi", -999)
            ap_ch = item.get("ch", "")
            ch_prefix = f"{ap_ch}ch " if ap_ch else ""
            rssi_text = f"{ch_prefix}{rssi}dB" if rssi > -999 else f"{ch_prefix}--dB"

            # 右端の表示（例: "11ch -45dB"）と重ならないようSSIDを省略
            has_jp = any(ord(c) > 0x7F for c in ssid_disp)
            max_len = 8 if has_jp else 13
            ssid_cut = (ssid_disp[:max_len] + "..") if len(ssid_disp) > max_len else ssid_disp
            label = f"{prefix}{ssid_cut}"

            if is_selected:
                text_color = "white"
                rssi_color = "yellow"
            elif rssi >= -60:
                text_color = "white"
                rssi_color = "lightgreen"
            elif rssi >= -75:
                text_color = "lightgray"
                rssi_color = "cyan"
            else:
                text_color = "gray"
                rssi_color = "gray"

            draw.text((6, y_pos), label, font=font_sm, fill=text_color)
            draw.text((152, y_pos), rssi_text, font=font_sm, fill=rssi_color)
        else:
            label = f"{prefix}{ssid_disp}"
            draw.text((6, y_pos), label, font=font_sm, fill="white" if is_selected else "lightgray")

        #draw.text((6, y_pos), label, font=font_sm, fill="white" if is_selected else "lightgray")

    # 操作ガイド（下部）
    draw.line((0, 196, 240, 196), fill="gray")
    draw.text((6, 200), "U/D:AP  L/R:CH  KEY2:SCAN", font=font_sm, fill="lightgreen")
    draw.text((6, 218), "KEY1:REC/STOP  KEY3(2s):PWOFF", font=font_sm, fill="orange")

    device.display(img)

def start_capture():
    global is_capturing, cap_proc, final_file, ch_idx
    if is_capturing:
        return

    os.makedirs(CAPTURE_DIR, exist_ok=True)
    target = ap_list[ap_cursor]
    bssid = target["bssid"]

    # 特定APが選択されていて正規のチャンネル番号が判明している場合、必ずそのチャンネルに合わせる
    if bssid and target.get("ch"):
        try:
            target_ch = int(target["ch"])
            if target_ch in CHANNELS:
                ch_idx = CHANNELS.index(target_ch)
        except ValueError:
            pass

    ch = CHANNELS[ch_idx]
    ch_tag = "ALL" if ch == 0 else f"ch{ch}"
    ssid_tag = sanitize_filename(target["ssid"]) if bssid else "ALL"

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_path = f"{CAPTURE_DIR}/cap_{ts}_{ch_tag}_{ssid_tag}"
    final_file = f"{base_path}.pcap"

    # 同名ファイルが存在する場合は _1, _2... と連番を付けて上書きを防ぐ
    counter = 1
    while os.path.exists(final_file):
        final_file = f"{base_path}_{counter}.pcap"
        counter += 1

    if os.path.exists(raw_temp_file):
        os.remove(raw_temp_file)

    if ch > 0:
        set_channel(ch)

    cap_proc = subprocess.Popen(
        ["tcpdump", "-i", IFACE, "-w", raw_temp_file, "-U"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    is_capturing = True

def stop_capture():
    global is_capturing, cap_proc
    if not is_capturing or cap_proc is None:
        return
    cap_proc.send_signal(signal.SIGINT)
    try:
        cap_proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        cap_proc.kill()
    cap_proc = None
    is_capturing = False

    # 選択されたSSIDに関わらず、そのチャンネルの全パケットをRadiotap形式に変換して保存
    if os.path.exists(raw_temp_file):
        run_cmd(["editcap", "-T", "ieee-802-11-radiotap", raw_temp_file, final_file])
        os.remove(raw_temp_file)

def main():
    global ch_idx, hop_timer, hop_idx, ap_list, ap_cursor

    setup_monitor_mode()
    set_channel(CHANNELS[ch_idx])
    draw_main("READY", "Select CH & Press KEY2", "lightgreen")
    last_ip_check = time.time()
    last_ip = get_wired_ip()

    try:
        while True:
            # 3秒ごとに有線LANの挿抜（IP変化）をチェックして画面更新
            if time.time() - last_ip_check >= 3.0:
                curr_ip = get_wired_ip()
                if curr_ip != last_ip:
                    last_ip = curr_ip
                    draw_main("REC..." if is_capturing else "READY",
                              os.path.basename(final_file) if is_capturing else "LAN status updated",
                              "red" if is_capturing else "lightgreen")
                last_ip_check = time.time()

            # チャンネル変更 (ジョイスティック左右)
            if GPIO.input(KEY_LEFT) == GPIO.LOW or GPIO.input(KEY_RIGHT) == GPIO.LOW:
                step = 1 if GPIO.input(KEY_RIGHT) == GPIO.LOW else -1
                ch_idx = (ch_idx + step) % len(CHANNELS)
                ch = CHANNELS[ch_idx]
                if not is_capturing:
                    ap_list = [{"ssid": "[ALL in CH]", "bssid": None, "rssi": None, "ch": None}]
                    #ap_list = [{"ssid": "[ALL in CH]", "bssid": None}]
                    ap_cursor = 0
                if ch > 0:
                    set_channel(ch)
                draw_main("REC..." if is_capturing else "READY",
                          os.path.basename(final_file) if is_capturing else "Press KEY2 to scan",
                          "red" if is_capturing else "lightgreen")
                time.sleep(0.22)

            # AP選択 / ページ送り (ジョイスティック上下・待機中のみ)
            if not is_capturing and len(ap_list) > 1:
                if GPIO.input(KEY_DOWN) == GPIO.LOW:
                    ap_cursor = (ap_cursor + 1) % len(ap_list)
                    draw_main("READY", f"Target: {ap_list[ap_cursor]['ssid']}", "lightgreen")
                    time.sleep(0.2)
                elif GPIO.input(KEY_UP) == GPIO.LOW:
                    ap_cursor = (ap_cursor - 1) % len(ap_list)
                    draw_main("READY", f"Target: {ap_list[ap_cursor]['ssid']}", "lightgreen")
                    time.sleep(0.2)

            # KEY1: キャプチャ開始 / 停止
            if GPIO.input(KEY1) == GPIO.LOW:
                if not is_capturing:
                    start_capture()
                    draw_main("REC...", os.path.basename(final_file), "red")
                else:
                    draw_main("SAVING...", "Converting pcap...", "yellow")
                    stop_capture()
                    draw_main("READY", "Saved!", "lightgreen")
                time.sleep(0.4)

            # KEY2: 選択中チャンネルのSSIDスキャン（待機中のみ）
            if GPIO.input(KEY2) == GPIO.LOW:
                if not is_capturing:
                    draw_main("SCANNING...", f"Wait {SCAN_DURATION} sec...", "cyan")
                    ap_list = scan_aps_on_current_ch()
                    ap_cursor = 0
                    found_cnt = len(ap_list) - 1
                    msg = "No AP found" if found_cnt == 0 else f"Found {found_cnt} AP(s)"
                    draw_main("READY", msg, "lightgreen")
                time.sleep(0.3)

            # KEY3: 2秒長押しで安全シャットダウン
            if GPIO.input(KEY3) == GPIO.LOW:
                press_start = time.time()
                while GPIO.input(KEY3) == GPIO.LOW:
                    if time.time() - press_start >= 2.0:
                        draw_main("SHUTDOWN", "Stopping capture...", "orange")
                        stop_capture()
                        draw_main("POWER OFF", "Safe to unplug soon", "red")
                        time.sleep(1)
                        device.backlight(False)
                        os.system("sudo shutdown -h now")
                        return
                    time.sleep(0.1)

            # ALL (Hop) 選択中のチャンネル巡回処理
            if is_capturing and CHANNELS[ch_idx] == 0:
                if time.time() - hop_timer >= 0.5:
                    set_channel(hop_idx)
                    hop_idx = 1 if hop_idx >= 13 else hop_idx + 1
                    hop_timer = time.time()

            time.sleep(0.05)

    finally:
        stop_capture()
        GPIO.cleanup()


if __name__ == "__main__":
    main()

