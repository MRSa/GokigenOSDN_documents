# 09. 環境構築・ビルド手順書

## 1. 開発環境要件
- **Flutter SDK**: （例: 3.x.x 以上 / `flutter --version` で確認）
- **Dart SDK**: （例: 3.x.x 以上）
- **必須ツールチェーン**:
  - Windows: Visual Studio（C++によるデスクトップ開発）
  - Android: Android SDK / JDK 17
  - Linux: `clang`, `cmake`, `ninja-build`, `pkg-config`, `libgtk-3-dev`
  - Web: Google Chrome / Edge

## 2. セットアップ・ビルドコマンド
```bash
# 依存パッケージ取得
flutter pub get

# 静的解析・テスト
flutter analyze
flutter test

# 各プラットフォーム向けビルド
flutter build windows
flutter build apk
flutter build linux
flutter build web
```

## 3. プラットフォーム固有設定の変更履歴
※ `android/`, `windows/`, `linux/`, `web/` 配下の設定ファイルを変更した場合は、必ず以下に理由を記録する。

| 対象OS | 変更ファイルパス | 変更内容・理由 |
| :--- | :--- | :--- |
| （例: Android） | `android/app/src/main/AndroidManifest.xml` | インターネット通信権限（`INTERNET`）の追加 |

## 4. 外部パッケージ採用一覧（`pubspec.yaml`）
※ 単純性を保つため、外部パッケージ追加時は必ず用途と理由を記載する。

| パッケージ名 | 用途 | 採用理由・代替検討 |
| :--- | :--- | :--- |
| （例: `flutter_riverpod`） | 状態管理 | UIとロジックの分離・テスト容易性のため |

