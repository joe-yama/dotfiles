#!/usr/bin/env bash
set -euo pipefail

# mlx-serve (ddalcu、Zig+Metal のネイティブ LLM サーバー) の公式リリースバイナリを
# ~/.local/opt/mlx-serve に配置する。llama.cpp と同じ方式 (build/version を dotfiles で固定)。
#
# 2026-09-05 の実機 A/B で Qwen3.8-Flash-Next の decode が llama.cpp の約 2 倍
# (short 70 vs 34 tok/s、24k 後 58 vs 26 tok/s) だったため mlx-serve に切り替えた
# (docs/mlxserve-ab-20260905.md)。2026-12-21 から llama-swap を外し、単一モデルを
# LaunchAgent local.mlx-serve が直接常駐させる (docs/local-llm-architecture.md)。
#
# Homebrew formula (ddalcu/mlx-serve tap) は同じ tarball を入れて install_name_tool で
# rpath を書き換えるだけ。tarball の配置 (mlx-serve-macos-arm64/{mlx-serve,lib/}) を
# 崩さなければ @executable_path/lib のまま動くので、formula を経由せず直接展開する。
#
# 更新手順: MLX_SERVE_VERSION と MLX_SERVE_SHA256 を書き換える (sha256 は
#           https://raw.githubusercontent.com/ddalcu/mlx-serve/main/Formula/mlx-serve.rb に載る)
#           → chezmoi apply (この script が再実行される)
#           → launchctl kickstart -k gui/$UID/local.mlx-serve
# LaunchAgent local.mlx-serve が ~/.local/opt/mlx-serve/current/mlx-serve-macos-arm64/mlx-serve を参照する。
#
# 履歴: 26.9.1 (2026-09-05 導入) → 26.9.2 (2026-09-12、prefix cache 追従 / 長文 OOM でサーバが死なない /
#       JSON 制約デコード高速化 / MTP の文脈長による自動 on-off。docs/llmdaily20260912.md の (c) 参照)。
#       → 26.9.3 (2026-09-17、MoE decode / Flash-Next prefill 高速化、JSON schema でも thinking 維持 #407、
#       共有 system prompt の毎ターン再 prefill 修正 #390、prefill が 8192 刻みになりピーク約 +3GB。
#       sha256 は Formula 未掲載だったため tarball を取得して実計算。docs/llmdaily20260916.md の (c) 参照)。
#       → 26.11.1 (2026-11-04、26.9.5〜26.10.3 を飛ばして更新。Flash-Next decode/prefill 高速化、
#       並列長文の待ち合わせ (OOM 回避)、--os-reserve-gib、投機デコードが既定 on、thinking 予算は
#       reasoning_effort 未指定で low=2048。sha256 は Formula 掲載値 = Release asset digest)。
#       → 26.11.2 (2026-11-08、MLX 0.32.5、macOS によるモデル退避の防止、Flash-Next の SSD 退避後の
#       分岐再開をチェックポイントから、エージェント次ターンでのキャッシュ済み応答の再利用、画像+並列での
#       クラッシュ修正、reasoning_effort が思考を打ち切らなくなった (上限は reasoning budget のみ)。
#       sha256 は Formula 掲載値 = Release asset digest)。
#       → 26.12.6 (2026-12-21、llama-swap 撤去と同時。ttl の代わりに --idle-evict-secs で無アクセス時に
#       モデルを降ろす (実測: 降ろすと wired 81→5GB、次のリクエストで 13 秒かけて再ロード)。
#       sha256 は Release asset digest)。
#
# モデルは ~/.mlx-serve/models/<org>/<repo>/ に置く (`mlx-serve pull <org/repo>` か手動)。
# ⚠️ `mlx-serve pull` は既存ディレクトリの欠落シャードを検出しないので、手動取得したときは
#    HF API (?blobs=true) の siblings サイズと全ファイルを照合すること。
MLX_SERVE_VERSION="26.12.6"
MLX_SERVE_SHA256="0fc4cddd1fdb2ec8735685be384a15e49909de6186fb05c8b172ffdd93635fdf"

PREFIX="$HOME/.local/opt/mlx-serve"
DEST="$PREFIX/mlx-serve-$MLX_SERVE_VERSION"
BIN="$DEST/mlx-serve-macos-arm64/mlx-serve"
ARCHIVE="mlx-serve-bin-macos-arm64.tar.gz"
URL="https://github.com/ddalcu/mlx-serve/releases/download/v$MLX_SERVE_VERSION/$ARCHIVE"

if [ -x "$BIN" ]; then
  echo "mlx-serve $MLX_SERVE_VERSION already installed at $DEST"
else
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  echo "Downloading $URL"
  curl -fsSL -o "$tmp/$ARCHIVE" "$URL"
  echo "$MLX_SERVE_SHA256  $tmp/$ARCHIVE" | shasum -a 256 -c -
  mkdir -p "$DEST"
  # tarball のトップディレクトリは mlx-serve-macos-arm64/ (中に mlx-serve と lib/)
  tar xzf "$tmp/$ARCHIVE" -C "$DEST"
  test -x "$BIN"
fi

ln -sfn "mlx-serve-$MLX_SERVE_VERSION" "$PREFIX/current"
"$PREFIX/current/mlx-serve-macos-arm64/mlx-serve" --version

# 旧 version は残す (戻し用)。手で消す: rm -rf ~/.local/opt/mlx-serve/mlx-serve-<旧>
