#!/usr/bin/env bash
set -euo pipefail

# Paseo (getpaseo/paseo): omp をスマートフォンのブラウザ / Android アプリから操作するための
# デーモン + Web UI。pnpm のグローバルに入れ、LaunchAgent local.paseo が `paseo daemon run` で常駐させる。
# 待ち受けは 127.0.0.1:6767 のみで、tailscale serve が tailnet に HTTPS で公開する。
# 全体像: docs/local-llm-architecture.md
#
# listen / Web UI / relay / 許可ホストは LaunchAgent の環境変数で固定している (UI から変えられない)。
# ここでは config.json にしか置けない設定 (omp プロバイダの有効化) だけを書く。
# パスワードはデーモンが config.json にハッシュで保存する。初回だけ手で設定する:
#   paseo daemon set-password
#
# node-pty / msgpackr-extract はネイティブビルドが要る。pnpm 11 は依存のビルドスクリプトを
# 既定で止めるので --allow-build で許可する。
#
# 更新: chezmoi apply がこの script を再実行するのは内容が変わったときだけ。
#       手で上げるときは pnpm add -g @getpaseo/cli@latest → launchctl kickstart -k gui/$UID/local.paseo
# PASEO_VERSION を書き換えると再実行される。
PASEO_VERSION="0.22.0"

export PNPM_HOME="${PNPM_HOME:-$HOME/Library/pnpm}"
export PATH="$PNPM_HOME/bin:/opt/homebrew/bin:$PATH"  # jq は Homebrew

if ! command -v pnpm >/dev/null 2>&1; then
  echo "pnpm not found — skip Paseo install"
  exit 0
fi

pnpm add -g "@getpaseo/cli@$PASEO_VERSION" --allow-build=node-pty,msgpackr-extract
paseo --version

# プロバイダは omp だけ。Paseo は既定で claude / codex / copilot / opencode / pi / antigravity / muse も
# 有効にする (クラウドのモデルを使うものもある) ので明示的に切る。
# agents.providers はキーが動的なのでドット記法で 1 項目だけ set できない。既存の値にマージして丸ごと書き戻す。
current="$(paseo daemon config get agents.providers --json | jq -c '.value // {}')"
paseo daemon config set agents.providers "$(jq -cn --argjson c "$current" '$c * {
  omp: {enabled: true},
  claude: {enabled: false}, codex: {enabled: false}, copilot: {enabled: false},
  opencode: {enabled: false}, pi: {enabled: false}, antigravity: {enabled: false}, muse: {enabled: false}
}')" >/dev/null
paseo daemon config get agents.providers --json | jq -c .value
