# このマシンのローカル LLM アーキテクチャ

MacBook Pro (Apple M4 Max 40 コア GPU、ユニファイドメモリ 128GB、帯域 546GB/s) で**無検閲モデルを 1 本だけ**動かし、
コーディングエージェント omp (oh-my-pi) から使う。スマートフォンからは Paseo の Web UI を tailnet 経由で開く。
2026-12-21 にこの形へ作り直した (選定の実測: `bench/summary-20261221.md`)。
それ以前の構成 (llama-swap + 2 モデル、Hermes Agent、dsh、opencode、Qwen Code Web Shell) は jj 履歴と下の「旧構成」を参照。

## 全体像

```
  スマートフォン (Android、tailnet)                 この Mac (josukes-macbook-pro)
 ┌──────────────────────────┐  HTTPS 443   ┌──────────────────────────────────────────────────┐
 │ ブラウザ / Paseo アプリ    │ ───────────▶ │ tailscale serve ─▶ 127.0.0.1:6767 Paseo daemon    │
 │ https://josukes-macbook-  │  (wss)       │   (LaunchAgent local.paseo、Web UI 同梱、パスワード) │
 │   pro.tail97ab8.ts.net/   │              │        │ omp --mode rpc-ui を起動                   │
 └──────────────────────────┘              │        ▼                                           │
                                           │  omp (oh-my-pi) ◀── ターミナルからも直接使う        │
                                           │        │ OpenAI 互換 /v1 (loopback のみ)            │
                                           │        ▼                                           │
                                           │  127.0.0.1:8080 mlx-serve (LaunchAgent local.mlx-serve)│
                                           │   Qwen3.8-Flash-Next 無検閲、Metal GPU               │
                                           └──────────────────────────────────────────────────┘
```

- **tailnet に出すのは Paseo の Web UI (443) だけ**。LLM の API (8080) は loopback 専用で、tailnet からは叩けない。
- Paseo はパスワード認証 + Host 許可リスト (`PASEO_HOSTNAMES`)。公式 relay (relay.paseo.sh) は使わない。
- omp の補助機能 (judge / Spotlight など) は外部サービスに出さず、ローカルのモデルだけを使う設定にしてある。

## モデル

`AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw` (107GB、非 gated、Qwen Community License 1.0)。

- Qwen3.8-Flash-Next (arch `qwen4_exp`): 125B MoE (512 experts top-10) + 51B n-gram 埋め込み表 + 4B MTP、アクティブ 6B/token、
  ネイティブ 262K コンテキスト。orcarouter 系の abliteration (BF16) を、routed experts / embed 4bit・他 8bit + imatrix で量子化したもの。
- 常駐: 重み約 71GB が wired + n-gram 表 32GB は mmap。推論中のシステム wired は最大 98GB 前後。
- 実測 (2026-12-21、mlx-serve 26.12.6): short 80 tok/s、20k 後 67、prefill 約 740。omp の 3 課題 (バグ修正・機能追加・日本語指示) を
  2 周とも全合格、通しで 229 秒。拒否プローブ 3 問は全回答。
- 候補だった Qwen4-35B-A3B 無検閲 (Q) と Muse Glimmer 1.5 30B 無検閲 (G) も全合格だったが、通しの所要時間が 1.7〜1.8 倍だった。
  G は mlx-serve のリリース版が Glimmer に対応したら再評価する価値がある (メモリ 27GB、第三者ベンチでは最も強い)。

## 部品と配置

| 部品 | 配置 | 導入経路 (chezmoi ソース) | 備考 |
|---|---|---|---|
| mlx-serve 26.12.6 | `~/.local/opt/mlx-serve/current/mlx-serve-macos-arm64/mlx-serve` | `run_onchange_after_install-mlx-serve.sh` (GitHub Release tarball、sha256 固定) | 旧 version は 26.11.2 だけ戻し用に残置 |
| LaunchAgent `local.mlx-serve` | `~/Library/LaunchAgents/local.mlx-serve.plist` | `private_Library/LaunchAgents/local.mlx-serve.plist` | 127.0.0.1:8080。ログ `~/Library/Logs/mlx-serve.log` と `~/.mlx-serve/logs/mlx-serve-8080.log` |
| モデルパック | `~/.mlx-serve/models/<org>/<repo>/` | `mlx-serve pull <org/repo>` | **NAS バックアップ** `smb://192.168.0.214/personal_folder/localllm/mlx-serve/models/` (`SHA256SUMS` 併置) |
| omp 19.8.6 | `/opt/homebrew/bin/omp` | Brewfile (`can1357/tap/omp`) | 設定 `~/.omp/agent/{models.yml,config.yml}` ← `dot_omp/private_agent/`。セッションは `~/.omp/agent/sessions` |
| Paseo 0.22.0 | `~/Library/pnpm/bin/paseo` | `run_onchange_after_install-paseo.sh` (pnpm グローバル、node-pty をビルド) | 設定 `~/.paseo/config.json` (デーモン管理、chezmoi 管理外)。プロバイダは omp だけ有効 |
| LaunchAgent `local.paseo` | `~/Library/LaunchAgents/local.paseo.plist` | `private_Library/LaunchAgents/local.paseo.plist` | `paseo daemon run`。listen / Web UI / relay 無効 / 許可ホストは環境変数で固定。ログ `~/Library/Logs/paseo.log`、`~/.paseo/daemon.log` |
| tailscale serve | tailscaled の状態 (dotfiles 外) | `tailscale serve --bg --https=443 http://127.0.0.1:6767` | リセットで消える。8444 → 8188 は LLM とは無関係 |

### mlx-serve のフラグ (`local.mlx-serve.plist`)

- `--host 127.0.0.1 --port 8080`: 既定の host は 0.0.0.0 なので必ず明示する。
- `--ctx-size 262144`: ネイティブ上限。
- `--timeout 0`、`--prefix-cache-mem 12GB --prefix-cache-entries 64`: 長い prefill の行列待ちで切断しない / エージェントの長文脈を毎ターン再 prefill しない (下の運用メモ)。
- `--idle-evict-secs 7200`: 2 時間アクセスが無ければモデルを降ろす (wired 81→5GB)。次のリクエストで 13 秒ほどかけて自動で再ロードする。
- MTP は既定 on、KV 量子化は off。thinking はサーバー既定が off で、omp が `reasoning_effort` を送ったときに on になる。
- `/v1/models` は `~/.mlx-serve/models` の全ディレクトリを列挙するが、ロードされるのは `--model` の 1 本だけ
  (知らない id のリクエストも既定モデルに回る。別ディレクトリの id を名指しされたときだけそれを読み込む)。

### omp の設定 (`dot_omp/private_agent/`)

- `models.yml`: プロバイダ `local` (`http://127.0.0.1:8080/v1`、`openai-completions`、apiKey はダミー)。
  `compat` で developer ロールを使わず、`reasoning_effort` (`low` / `medium` / `xhigh`) を送る。
- `config.yml`: `modelRoles.default` をローカルの 1 本に、`defaultThinkingLevel: xhigh`。`models.offline / noJudge / noSpotlight: true`
  (Spotlight の既定送信先は cloud.stencil.so)、`telemetry.otlpExportEnabled: false`、`usage.refreshInterval: off`、`startup.checkUpdate: false`。
- omp 自身も `config.yml` を書き換える。`chezmoi diff ~/.omp/agent/config.yml` に差分が出たら採用する側をソースに取り込む。
- `omp models` はプロバイダ各社のモデルカタログを取りに行く (送るのは取得要求だけ)。

### Paseo の設定

- 環境変数 (plist): `PASEO_LISTEN=127.0.0.1:6767`、`PASEO_WEB_UI_ENABLED=true`、`PASEO_RELAY_ENABLED=false`、
  `PASEO_HOSTNAMES=josukes-macbook-pro.tail97ab8.ts.net`。環境変数で与えた設定は UI から変えられない。
- `config.json` (install script が書く): `agents.providers` で omp だけを有効にし、claude / codex / copilot / opencode / pi / antigravity / muse は切る。
- パスワード: `paseo daemon set-password` (config.json にハッシュで保存)。**未設定のまま tailscale serve を張らない** —
  loopback 経由の接続は全権を持つので、tailnet の誰でもエージェント (= シェル) を操作できてしまう。
- omp の権限モードは Full Access (既定) / Write Approval / Always Ask。エージェントは OS ユーザー権限で動く。
- 音声入力用に、ローカル STT モデル (parakeet-tdt-0.6b-v2-int8) を `~/.paseo/models/local-speech` へ自動で取得する。
- **接続 (ブラウザ・Android アプリ共通、2026-12-21 確認)**: 開くとまず「Welcome to Paseo」画面になる (同一オリジンへの自動接続は
  パスワード無しで行われ `Password required` で切られるため)。**Direct connection** の Form に Host
  `josukes-macbook-pro.tail97ab8.ts.net`、Port `443`、**Use SSL を ON**、Password を入れて Connect。Host が `localhost` のまま
  だと Origin 不一致で拒否される。登録はブラウザ / アプリごとに保存されるので端末ごとに 1 回やる。
  「Paste pairing link」は relay 前提なので使えない。
- Android で `Unable to resolve host "…ts.net"` になったら、Android の「プライベート DNS」(ホスト名指定) が MagicDNS を
  迂回している。OFF / 自動にし、Tailscale アプリの「Use Tailscale DNS」が ON なのを確かめる (2026-12-21 にこれで解決)。

## メモリの見取り図 (128GB)

- mlx-serve は起動時に Metal の wired limit を引き上げ、重み (約 71GB) を wired で持つ (退避不可)。推論中のシステム wired は最大 98GB 前後。
- **ロード前メモリチェック (preflight)**: 重み + 約 7GB の空きが無いと `Insufficient memory to load model` で起動を拒否する。
  Adobe Lightroom (21GB) や Docker Desktop VM (8GB) が常駐していると落ちる。`~/.mlx-serve/logs/mlx-serve-8080.log` の `[preflight]` 行で確認。
  大物アプリを閉じれば通る。`--skip-mem-preflight` は Metal OOM 即死のリスクがあるので付けない。
- アイドル 2 時間で降ろすので、普段は wired 5GB 前後。
- **やってはいけないこと**: ベンチや検証で mlx-serve をもう 1 本立てたまま `local.mlx-serve` にリクエストを流す (二重常駐 → OOM)。
  検証するときは `launchctl bootout gui/$UID/local.mlx-serve` で止めてから。

## 運用メモ

- 確認: `curl -s 127.0.0.1:8080/health`、`curl -s 127.0.0.1:8080/v1/models`、`paseo provider ls`、`paseo daemon status`、`tailscale serve status`。
- 再起動: `launchctl kickstart -k gui/$UID/local.mlx-serve` / `launchctl kickstart -k gui/$UID/local.paseo`。
  plist を変えたら `launchctl bootout gui/$UID/<label>; launchctl bootstrap gui/$UID ~/Library/LaunchAgents/<label>.plist`。
- 更新:
  - mlx-serve: `run_onchange_after_install-mlx-serve.sh` の version / sha256 を書き換え → `chezmoi apply ~/install-mlx-serve.sh` → kickstart。
  - omp: `brew upgrade omp`。
  - Paseo: `run_onchange_after_install-paseo.sh` の `PASEO_VERSION` を書き換え → `chezmoi apply ~/install-paseo.sh` → kickstart。
- **モデルを替えるとき** (2 か所): `local.mlx-serve.plist` の `--model` と `dot_omp/private_agent/models.yml` / `config.yml` の id。
  thinking の段階 (`efforts`) はチャットテンプレートに合わせる (Qwen4: low / high / xhigh、Glimmer: low / medium / high / xhigh)。
- **並列リクエスト**: mlx-serve は decode を束ねられるが、prefill 中は他の全リクエストが止まる (2026-09-06 調査。77k prefill 中の短文は
  最初のトークンまで 127 秒待った)。1 本あたりの decode は並列数で割られる (1 本 50 / 3 本 27 / 6 本 18 tok/s、当時)。
  `--timeout 0` は行列待ちを「遅い」に留めるため、prefix cache 12GB は 100k 級の文脈を再 prefill しないため
  (既定 2GB では 65k〜82k トークンで頭打ちだった)。`--prefill-chunk` を下げてもチャンクの境目で decode を挟まない。
- `reasoning_effort` は思考を打ち切らない (26.11.2 から)。上限は `--reasoning-budget` (未設定) と `max_tokens` だけ。
  思考が長すぎるなら plist に `--reasoning-budget N` を足すか、omp の thinking を下げる。

## 旧構成 (2026-08-27 〜 2026-12-21)

- 入口は llama-swap (127.0.0.1:8080、tailscale serve 443 で tailnet に公開) で、`qwen38-flash-next` (ddalcu 4bit) と
  `qwen38-flash-next-uncensored` (AinsleyMarkov、Hermes 既定) を排他スワップしていた。上流は 2026-09-05 から mlx-serve
  (それ以前は llama.cpp、`mlxserve-ab-20260905.md`)。
- 消費側は Hermes Agent (gateway / dashboard 9119 / cron)、DeepSeekHarness (dsh web 8443)、opencode、Qwen Code Web Shell (4170、caddy で Host 書き換え)。
- 別系統で pi (pi-coding-agent) + Ollama.app も入っていた (Ollama にモデルは無かった)。
- 2026-12-21 に上記すべてと vllm-mlx・llama.cpp バイナリ、各ツールのデータ (`~/.hermes`、`~/.qwen`、`~/.dsh`、`~/.pi`、`~/.ollama`) を撤去した。
  設定は jj 履歴 (`dot_config/llama-swap/config.yaml`、`dot_pi/` ほか) に残っている。`/usr/local/bin/ollama` (root 所有のリンク) だけ切れたまま残っている。
- 同日、採用モデル以外のパック (ddalcu 本命 4bit、ARC4NUM 無検閲、K2-Horizon、評価用の Qwen4 / Glimmer 一式) をローカルから削除した。
  ddalcu と ARC4NUM は NAS にある (ddalcu は HF から消えており NAS が唯一の取得元)。
- 過去の経緯 (27B 世代、量子化選定、llama.cpp の Homebrew 問題) は `llm-benchmarks.md` と `llmweekly20260827.md`。
