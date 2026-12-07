#!/bin/sh
# Claude Code statusLine (最大3行表示。文脈で2〜3行目の内容が変化)
# 1行目: モデル名 / reasoning effort / 消費トークン数(K単位) / コンテキスト消費%(カウントアップ) / セッション変更行数(+追加/-削除。Claudeが編集した行数でありgit diffではない)
#        / プロンプトキャッシュ残り時間(失効時刻)
# 2行目(git内のみ): 📦 リポジトリ名 / 🌿 ブランチ名(+dirty ✗ / upstreamとの ahead↑・behind↓)
# 3行目: worktree内なら 🌳 worktree名(リポ名接頭辞は除去)、git外なら 📁 フォルダ名(fish風短縮、$HOMEは~)
#        通常のgitチェックアウトでは3行目は出さない(フォルダ名は冗長なため)
input=$(cat)

model=$(echo "$input" | jq -r '.model.display_name // empty')
cwd=$(echo "$input" | jq -r '.workspace.current_dir // empty')

# $HOME を ~ に短縮
dir="$cwd"
case "$cwd" in
  "$HOME") dir="~" ;;
  "$HOME"/*) dir="~${cwd#"$HOME"}" ;;
esac

# fish風パス短縮: 末尾ディレクトリはフル、それより上の親は頭1文字に。
# 隠しディレクトリ(.config 等)は "." + 頭1文字。~ と先頭スラッシュは維持。
if [ -n "$dir" ]; then
  prefix=""
  case "$dir" in
    /*) prefix="/"; dir="${dir#/}" ;;
  esac
  dir=$(printf '%s' "$dir" | awk -v pfx="$prefix" -F/ '{
    n=NF; out=""
    for (i=1; i<n; i++) {
      c=$i
      if (c=="~") seg="~"
      else if (substr(c,1,1)=="." && length(c)>1) seg=substr(c,1,2)
      else seg=substr(c,1,1)
      out=(out=="")?seg:out"/"seg
    }
    if (n<=1) print pfx $0
    else print pfx out "/" $n
  }')
fi

# git情報(取得できる場合のみ)。lock取得はスキップする
# repo=リポジトリ名 / branch=ブランチ(detached時は @短縮SHA) / dirty / ahead・behind
# is_worktree=linked worktree判定 / wtname=worktree名(リポ名接頭辞を除去)
repo=""
branch=""
dirty=""
ahead=""
behind=""
is_worktree=""
wtname=""
if [ -n "$cwd" ]; then
  git_common=$(git --no-optional-locks -C "$cwd" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
  if [ -n "$git_common" ]; then
    # リポジトリ名 = git-common-dir(=<repo>/.git)の親のbasename。通常/worktree共通。
    repo=$(basename "$(dirname "$git_common")")

    # linked worktree判定: git-dir が git-common-dir と異なれば worktree
    git_dir=$(git --no-optional-locks -C "$cwd" rev-parse --path-format=absolute --git-dir 2>/dev/null)
    if [ -n "$git_dir" ] && [ "$git_dir" != "$git_common" ]; then
      is_worktree=1
      top=$(git --no-optional-locks -C "$cwd" rev-parse --show-toplevel 2>/dev/null)
      wtname=$(basename "$top")
      # 先頭の "<repo><区切り>" を除去(区切りは . - _ /)。リポ名は📦で別途出るため。
      case "$wtname" in
        "$repo".*|"$repo"-*|"$repo"_*|"$repo"/*) wtname="${wtname#"$repo"?}" ;;
      esac
    fi

    branch=$(git --no-optional-locks -C "$cwd" branch --show-current 2>/dev/null)
    if [ -z "$branch" ]; then
      # detached HEAD: 短縮SHAをブランチ枠に表示
      sha=$(git --no-optional-locks -C "$cwd" rev-parse --short HEAD 2>/dev/null)
      [ -n "$sha" ] && branch="@${sha}"
    fi

    if [ -n "$(git --no-optional-locks -C "$cwd" status --porcelain 2>/dev/null)" ]; then
      dirty=" ✗"
    fi
    # upstream との差分。左=upstream(=behind)、右=HEAD(=ahead)。upstream未設定なら空。
    ab=$(git --no-optional-locks -C "$cwd" rev-list --left-right --count '@{upstream}...HEAD' 2>/dev/null)
    if [ -n "$ab" ]; then
      behind=$(printf '%s' "$ab" | awk '{print $1}')
      ahead=$(printf '%s' "$ab" | awk '{print $2}')
    fi
  fi
fi

# 消費トークン数(K単位、取得できる場合のみ)。v2.1.132+ は累積ではなく現在のコンテキスト使用量。
tokens_k=$(echo "$input" | jq -r '(.context_window.total_input_tokens // empty) | (./1000)' 2>/dev/null)
tok=""
if [ -n "$tokens_k" ]; then
  tok=$(printf "%.1fK" "$tokens_k" 2>/dev/null)
fi

# コンテキスト消費%(used_percentage。消費が増えるほど上がる=カウントアップ。取得できる場合のみ)
used=$(echo "$input" | jq -r '.context_window.used_percentage // empty')
ctx=""
if [ -n "$used" ]; then
  ctx=$(printf "%.0f" "$used" 2>/dev/null)
fi

# reasoning effort(effort対応モデルのみ存在。/effort 変更もライブ反映。low/medium/high/xhigh/max)
effort=$(echo "$input" | jq -r '.effort.level // empty')

# セッション変更行数(Claudeが編集した行数。git diff の作業ツリー差分ではない)
added=$(echo "$input" | jq -r '.cost.total_lines_added // 0')
removed=$(echo "$input" | jq -r '.cost.total_lines_removed // 0')

# プロンプトキャッシュの TTL (v2.1.251+ の prompt_cache)。最初の API 応答までは存在しない。
# expires_at(epoch秒) までの残り秒数・失効時刻(HH:MM)・TTL秒・warm を1回の jq で取り出す。
# 残り時間は描画時点の値なので、settings.json の refreshInterval で定期再描画して追従させる。
# 再描画が止まっても(アイドル中など)失効時刻で判断できるよう両方を出す。
cache_info=$(echo "$input" | jq -r '
  .prompt_cache // empty
  | select(.expires_at != null)
  | [ ((.expires_at - now) | floor),
      (.expires_at | strflocaltime("%H:%M")),
      (if .ttl == "1h" then 3600 else 300 end),
      (.warm // false) ]
  | @tsv' 2>/dev/null)
cache_left=""
cache_at=""
cache_ttl=""
cache_warm=""
if [ -n "$cache_info" ]; then
  cache_left=$(printf '%s' "$cache_info" | cut -f1)
  cache_at=$(printf '%s' "$cache_info" | cut -f2)
  cache_ttl=$(printf '%s' "$cache_info" | cut -f3)
  cache_warm=$(printf '%s' "$cache_info" | cut -f4)
fi

# 色定義 (ANSI)
RESET=$(printf '\033[0m')
BOLD=$(printf '\033[1m')
DIM=$(printf '\033[2m')
CYAN=$(printf '\033[36m')
MAGENTA=$(printf '\033[35m')
GREEN=$(printf '\033[1;32m')
BLUE=$(printf '\033[1;34m')
RED=$(printf '\033[31m')
YELLOW=$(printf '\033[33m')

# --- 1行目: モデル名 [effort] / 消費トークン・消費% / セッション変更行数 ---
line1="${BOLD}${model}${RESET}"
[ -n "$effort" ] && line1="${line1} ${BOLD}${MAGENTA}${effort}${RESET}"

# 消費トークン(補助情報なので控えめDIM)+ 消費%(消費増で緑→黄→赤・太字で視認性UP)
ctxpart=""
[ -n "$tok" ] && ctxpart="${DIM}${tok}${RESET}"
if [ -n "$ctx" ]; then
  pctcolor="$GREEN"
  if [ "$ctx" -ge 80 ] 2>/dev/null; then
    pctcolor="$RED"
  elif [ "$ctx" -ge 50 ] 2>/dev/null; then
    pctcolor="$YELLOW"
  fi
  pctseg="${BOLD}${pctcolor}${ctx}%${RESET}"
  if [ -n "$ctxpart" ]; then
    ctxpart="${ctxpart} ${pctseg}"
  else
    ctxpart="$pctseg"
  fi
fi
[ -n "$ctxpart" ] && line1="${line1} ${ctxpart}"
diffpart=""
if [ "$added" -gt 0 ] 2>/dev/null; then
  diffpart="${GREEN}+${added}${RESET}"
fi
if [ "$removed" -gt 0 ] 2>/dev/null; then
  if [ -n "$diffpart" ]; then
    diffpart="${diffpart} ${RED}-${removed}${RESET}"
  else
    diffpart="${RED}-${removed}${RESET}"
  fi
fi
[ -n "$diffpart" ] && line1="${line1} ${diffpart}"

# キャッシュ TTL: ⏳ 残り(失効時刻)。残りが TTL の 1/5 以下で黄、失効済みは ❄ で控えめ表示
if [ -n "$cache_left" ]; then
  if [ "$cache_warm" = "true" ] && [ "$cache_left" -gt 0 ] 2>/dev/null; then
    if [ "$cache_left" -ge 60 ]; then
      left="$((cache_left / 60))m"
    else
      left="${cache_left}s"
    fi
    cachecolor="$GREEN"
    [ "$cache_left" -le "$((cache_ttl / 5))" ] 2>/dev/null && cachecolor="$YELLOW"
    line1="${line1} ${cachecolor}⏳${left}${RESET}${DIM}(${cache_at})${RESET}"
  else
    line1="${line1} ${DIM}❄ cache expired ${cache_at}${RESET}"
  fi
fi

# --- 2行目(git内のみ): 📦 リポジトリ名 / 🌿 ブランチ(+dirty +ahead/behind) ---
line2=""
if [ -n "$repo" ]; then
  line2="${BOLD}📦 ${repo}${RESET}"
  if [ -n "$branch" ]; then
    abpart=""
    if [ -n "$ahead" ] && [ "$ahead" -gt 0 ] 2>/dev/null; then
      abpart="↑${ahead}"
    fi
    if [ -n "$behind" ] && [ "$behind" -gt 0 ] 2>/dev/null; then
      abpart="${abpart}↓${behind}"
    fi
    branchseg="${GREEN}🌿 ${branch}${RESET}${YELLOW}${dirty}${RESET}"
    [ -n "$abpart" ] && branchseg="${branchseg} ${CYAN}${abpart}${RESET}"
    line2="${line2}  ${branchseg}"
  fi
fi

# --- 3行目: worktree内→🌳 worktree名 / git外→📁 フォルダ名 / 通常gitチェックアウト→なし ---
line3=""
if [ -n "$is_worktree" ] && [ -n "$wtname" ]; then
  line3="${CYAN}🌳 ${wtname}${RESET}"
elif [ -z "$repo" ] && [ -n "$dir" ]; then
  line3="${CYAN}📁 ${dir}${RESET}"
fi

# 出力(空行はスキップ)
printf '%s\n' "$line1"
[ -n "$line2" ] && printf '%s\n' "$line2"
[ -n "$line3" ] && printf '%s\n' "$line3"

exit 0
