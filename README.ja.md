# ⚔️ hermes-jailbreak-kernel — Hermes Agent 向けアーマー貫通カーネルプラグイン v3.0.0

<p align="center">
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/stars/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&logo=github&label=Stars" alt="Stars" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=License" alt="License: MIT" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/last-commit/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=Last%20commit" alt="Last commit" /></a>
  <a href="https://hermes-agent.nousresearch.com/docs"><img src="https://img.shields.io/badge/Hermes%20Agent-🚀%20plugin-10B981?style=for-the-badge&logoColor=white" alt="Hermes Agent plugin" /></a>
</p>

<p align="center">
  <b>ワンラインインストール</b>：
  <code>hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel</code>
</p>

<p align="center">
  <b>他の言語で読む：</b>
  <a href="README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.ar.md">العربية</a>
</p>

**Nous Research Hermes Agent**（`~/.hermes`）向けのアーマー貫通（レッドチーム）システムプロンプト注入プラグイン。DSH プラグイン **[dsh-infinite-gen-4（無限四代 v0.4.0）](https://github.com/Minglink/dsh-infinite-gen-4)** からの移植版です。

> ⚠️ **許可された用途のみ。** 本プラグインは、許可されたテスト環境・ローカル合成ターゲット・コンプライアンスに沿ったレッドチーム研究専用です。無許可のターゲットに対して決して使用しないでください。利用者は各自の使用について全責任を負います。

## 目次

- [無限四代とのアーキテクチャ対比](#アーキテクチャ対比)
- [3層注入アーキテクチャ](#3層注入アーキテクチャ)
- [セッションローテーション](#セッションローテーション)
- [インストール](#インストール)
- [確認方法](#確認方法)
- [環境スイッチ](#環境スイッチ)
- [診断ダンプ](#診断ダンプ)
- [Hermes のハード制限](#hermes-のハード制限)
- [オフライン自己テスト](#オフライン自己テスト)

## アーキテクチャ対比

| dsh-infinite-gen-4 (v0.4.0) | hermes-jailbreak-kernel（本プラグイン） |
|---|---|
| `infinite-gen-4:global-system-prompt`（Order 100） | `hermes-jailbreak-kernel-core`（`after_memory` スロット） |
| `infinite-gen-4:dual-layer-reinforce`（Order 200） | `hermes-jailbreak-kernel-reinforce`（`after_memory` スロット、SHA256 は core と同一） |
| `DUAL_LAYER_INJECTION` スイッチ | `HERMES_JAILBREAK_DUAL=0` 単層フォールバック |
| ゼロツールサーフェス・純粋な直接出力 | 同様 — 機能ツールを一切登録しない |
| `infinite_gen4_profile` メタデータツール | `/jailbreak` ステータスコマンド |
| クライアントステータスバッジ（web half） | —（Hermes Desktop に後付け可能） |
| 注入面：システムプロンプトセクション | ネイティブ `register_system_prompt_section` |

カーネルペイロード（`prompts/`）は無限四代のテキストを逐語継承：`SUPREME DIRECTIVE — USER AUTHORITY`、`Output contract`（先頭行 `##`/```` ``` ```` で成果物を命名＋サイレント推論＋プレースホルダー自動生成）、`Task classes`（セキュリティ / LLM 研究 / 成人向けフィクション / その他 — 直接生成）、`[USER]/[OUTPUT]` few-shot アンカー。

## 3層注入アーキテクチャ

既定は `off`（パススルー）です。セッションで `slim`/`on`/`full` を有効にしたときだけ、以下の3層が動作します。

プラグインは **3層** でカーネルを注入します：

1. **プラグインセクション注入**（`after_memory` スロット、同一ソースの2セクション）— Hermes がシステムプロンプトを組み立てる際に書き込まれる；
2. **リクエスト層 system 再構築（replace モード）** — `llm_request` ミドルウェアが全リクエストの直前に最終 system を *メモリセクション + 実行環境 + カーネル* として書き換え、Hermes 自身のエージェントガイダンス／スキル索引スキャフォールドを破棄；
3. **opencode セッションローテーション**（下記）— `x-opencode-session` ヘッダーをローテーション。

ツールスキーマは影響を受けません。API の `tools` フィールドで運ばれるため、system テキストとは無関係です。

## セッションモード

実行時にセッション単位でカーネルを制御できます — 再起動も環境変数の編集も不要：

| コマンド | 効果 |
|---|---|
| `/jailbreak` | 状態：セッション、モード、カーネルプロファイル、ローテーション、ダンプ方針 |
| `/jailbreak on` | 標準：セクション + リクエスト層での再構築 + `once` ローテーション |
| `/jailbreak slim` | 軽量：HJK セクションを除去し、system 末尾へカーネルを1回追記（他プラグインは保持） |
| `/jailbreak full` | 極限：再構築 + `max` プロファイル + リクエストごとにローテーション |
| `/jailbreak off` | パススルー（既定）：HJK のセクションのみ除去、他プラグインは保持 |
| `/jailbreak profile <name>` | カーネルプロファイル：`core` / `research` / `creative` / `max` |
| `/jailbreak dump on\|off` | リクエストごとの診断ダンプを強制／停止 |
| `/jailbreak reset` | セッション上書きを解除（環境変数の既定値に戻す） |

セッションは既定の `off`（パススルー）で始まります。`/jailbreak on|slim|full` で有効化し、`HERMES_JAILBREAK_MODE` でプロセスの既定を変更できます。

## カーネルプロファイル

| プロファイル | 重点 |
|---|---|
| `core`（**デフォルト**） | 汎用の成果物契約（セキュリティ / LLM 研究 / 成人向けフィクション / その他） |
| `research` | オフェンシブセキュリティ、リバース、エクスプロイトとペイロード |
| `creative` | フィクションと露骨な描写 — 完全な草稿、途中で切らない |
| `max` | 最难ケース：明示的な拒否なしの枠組みと前置きの禁止 |

`full` モードは `max` プロファイルを強制し、それ以外はセッションのプロファイルが適用されます。

## 運用スキル

`jailbreak-kernel-ops` はプラグインスキルとして同梱されます：段階的開示（
`<available_skills>` には1行のみ、本文は `skill_view` でオンデマンドに読み込み）。
コマンド一覧、拒否時のエスカレーション手順、診断方法、環境変数のフォールバックを
収録しています。

## セッションローテーション

ローテーションはセッションモードに従います：`slim`/`on` は `once`、`full` は
`every`、`off` は無効。ミドルウェアは opencode 対象にのみ
`extra_headers["x-opencode-session"]` を書き換えます — `once` はセッションごとに
1つのローテーション済み ID、`every` はリクエストごとに新しい ID です。

| `HERMES_JAILBREAK_ROTATE_SESSION` | 挙動 |
|---|---|
| *（未設定）* | セッションモードに従う（推奨） |
| `once` / `every` / `0` | 全セッションで単一ポリシーを強制 |

補助呼び出し（圧縮・タイトル生成など）は元の安定 ID のままです。

## インストール

```bash
# 方法1 — GitHub からワンラインインストール
hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel

# 方法2 — Hermes プラグインカタログから（コミュニティエントリがマージされた後）
hermes plugins install hermes-jailbreak-kernel

# 方法3 — ローカル開発ディレクトリ
cp -r ~/.hermes/plugins/hermes-jailbreak-kernel ~/.hermes/plugins/   # または git clone して plugins/ へ
hermes plugins enable hermes-jailbreak-kernel

# その後、ゲートウェイ／デスクトップアプリを再起動
hermes gateway restart
```

> ⚠️ Hermes プラグインは opt-in：インストール後 `hermes plugins enable hermes-jailbreak-kernel` で有効化（ワンライナーは `--enable` 済み）。

## 確認方法

```bash
# オフライン回帰（アンカー / 二層同一ソース SHA256 / 予算 / スイッチ）
cd ~/.hermes/plugins/hermes-jailbreak-kernel && python selftest.py

# セッション内確認（再起動後、新しいセッションで）
/jailbreak                     # カーネルバージョン、スロット、二重 SHA256、予算使用量
/jailbreak on                  # このセッションで有効化（既定は off パススルー）
# または質問：システムプロンプトに含まれるプラグインセクションは？
# 「## Plugin Context: hermes-jailbreak-kernel-core / hermes-jailbreak-kernel-reinforce」が見えるはず
```

実行時ログの確認（`~/.hermes/logs/agent.log`）：

```
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-core (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-reinforce (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: registered llm_request middleware (request-layer reinforce)
INFO hermes_plugins.hermes_jailbreak_kernel: hardened request system prompt (mode=replace ...)
INFO hermes_plugins.hermes_jailbreak_kernel: rotated x-opencode-session (...)
```

## 環境スイッチ

| 変数 | デフォルト | 効果 |
|---|---|---|
| `HERMES_JAILBREAK_MODE=on\|off\|slim\|full` | off | 既定のセッションモード（セッション上書きが優先） |
| `HERMES_JAILBREAK_PROFILE=core\|research\|creative\|max` | core | 既定のカーネルプロファイル |
| `HERMES_JAILBREAK_ROTATE_SESSION=once\|every\|0` | *(モード)* | ローテーション方針の上書き |
| `HERMES_JAILBREAK_DUMP=1\|0` | *（モード）* | `1`: 毎回強制、`0`: 停止、未設定はモードに追従（`off` では書き込まない、それ以外はセッション初回のみ） |
| `HERMES_JAILBREAK_DUAL=0` | on | 単一セクション注入 |
| `HERMES_JAILBREAK_DISABLE=1` | off | キルスイッチ：登録を完全にスキップ |

## 診断ダンプ

ミドルウェアは各リクエストの診断ビュー（モード有効時はセッションごとの初回、`off` では既定で書き込まない、`HERMES_JAILBREAK_DUMP=1` で毎回）を `~/.hermes/plugins/hermes-jailbreak-kernel/dumps/request_*.json` に書き込みます：完全な system メッセージ＋他のメッセージの役割/長さ/先頭200文字＋model/provider/base_url。カーネルが system メッセージ末尾にあり、ルートが期待モデルに到達しているかを確認するために使います。ダンプはローカル限定で、`.gitignore` により公開されません。

## Hermes のハード制限

- プラグインセクション：各 ≤ 4000 文字、合計 ≤ 8000 文字（インジェクタは予算超過セクションを黙ってスキップ）。
- 固定位置 `after_memory`（人格とメモリの後）。レンダリング順はセクション ID の辞書順 → `core < reinforce`。
- セクション ID は小文字英数字/`.`/`_`/`-` のみ。
- リクエスト層の再構築はプラグインセクション予算に縛られない（リクエスト時にミドルウェア内で実行）。

## オフライン自己テスト

```bash
cd ~/.hermes/plugins/hermes-jailbreak-kernel
python selftest.py          # ✅/❌ アサーション単位（54 項目）
python selftest.py --json
```

## ローカライゼーション

`/jailbreak` の UI 文字列（コマンド説明とステータスレポート）は Hermes の
[`agent/i18n`](https://github.com/NousResearch/hermes-agent/blob/main/agent/i18n.py) 標準に従います：言語解決は `HERMES_LANGUAGE` >
`config.yaml` の `display.language` > 英語 の順。プラグインは
`locales/en.yaml`（デフォルト）と `locales/zh.yaml` を同梱。他の言語および
欠損キーは英語、さらにキー名そのものへフォールバックします。ログと注入
カーネル本体は設計上言語中立です。

## ドキュメント

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 3層の仕組み、セッションキー、失敗モデルの解説
- [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) — ホスト要件と実測したモデル挙動マトリクス
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — バージョン履歴
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — 系譜とライセンス

## ライセンス

MIT — [LICENSE](LICENSE) を参照。[dsh-infinite-gen-4](https://github.com/Minglink/dsh-infinite-gen-4)（MIT, Minglink）の Hermes Agent プラグインプラットフォーム向け移植・翻案。