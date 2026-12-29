# 04. アーキテクチャ設計書

## 1. レイヤー構造と依存ルール
単純性を保つため、以下の3層構造とし、依存方向は **上位 → 下位の一方向** のみ許可する。

```text
[Presentation層 (Widget / View)]
       │  イベント通知・状態購読
       ▼
[Domain層 (State / Logic / Model)]
       │  データ読み書き要求
       ▼
[Data層 (Repository / Storage / Platform Adapter)]
```

## 2. 状態管理方針
- **採用手法**: （例: ChangeNotifier / ValueNotifier / Riverpod など）
- **原則**: Widget内にビジネスロジックや直接のI/O処理を書かない。

## 3. マルチプラットフォーム差異の吸収方針
- **対象**: Windows, Android, Linux, Web
- **ルール**:
  - `dart:io` は Presentation / Domain 層で直接 import しない。
  - ファイル保存・パス取得・ウィンドウ制御などOS依存処理は、Data層に抽象インターフェースを定義し、条件付きインポート（`if (dart.library.html)` / `if (dart.library.io)`）等で実装を切り替える。
