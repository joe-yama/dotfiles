#!/bin/bash
# PreToolUse permission gate
#
#   ask       取り消しにくい操作と、ほかの人に届く操作だけ
#   allow     gh api の読み取りと、op の状態確認
#   出力なし  それ以外。auto では自動判定に、default では通常の確認に進む
#
# Bypass では何も聞かない（2026-12-25 に決めた動き）。
# ふつうの push、PR の作成、rm、curl は聞かず、auto の自動判定に任せる。
set -euo pipefail

input=$(cat)
get() { jq -r "$1 // \"\"" <<<"$input"; }

decide() { # $1=ask か allow  $2=理由
  jq -n --arg d "$1" --arg r "$2" \
    '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:$d,permissionDecisionReason:$r}}'
  exit 0
}

if [ "$(get .permission_mode)" = "bypassPermissions" ]; then exit 0; fi

case "$(get .tool_name)" in
  Bash) ;;
  *__slack_send_message | *__slack_schedule_message) decide ask "Slackへの送信" ;;
  *) exit 0 ;;
esac

cmd=$(get .tool_input.command)
case "$cmd" in
  *'gh '* | *push* | *clean* | *filter-* | *chezmoi* | 'op '*) ;;
  *) exit 0 ;;
esac

# ヒアドキュメントの本文は、文章やスクリプトの中身なので見ない。続く空白は1つにそろえる
body=$(awk '
  stop != "" { line = $0; sub(/^[ \t]+/, "", line); if (line == stop) stop = ""; next }
  { print }
  !/<<</ && match($0, /<<-?[ \t]*["\047\\]?[A-Za-z_][A-Za-z0-9_]*/) {
    stop = substr($0, RSTART, RLENGTH); gsub(/[^A-Za-z0-9_]/, "", stop)
  }' <<<"$cmd" | tr -s ' \t' ' ')

# コマンドの先頭（行頭、区切り文字、do や then のあと）だけに一致させる。
# 引用符の中は区別しないので、文章に「; git push --force」とあれば聞く（12/16〜25の記録では1回）
lead='(^|[;&|({`]|(^| )(do|then|else|nohup|time|xargs( -[^ ]+)*|timeout [0-9]+[smh]?) ) ?([A-Za-z_][A-Za-z0-9_]*=[^ ]* )*(/[^ ;&|]*/)?'
git='git( -[cC] [^ ]+)*'

found() { # 一致したコマンドを、区切り文字の手前まで1行ずつ返す
  grep -Eo "${lead}($1)([ )\`][^;&|]*|\$)" <<<"$body" | sed -E 's/^[;&|({` ]+//; s/[ )`]+$//' | grep -Ev -- ' (--help|-h)( |$)' || true
}
ask_if() { # $1=聞く理由  $2=コマンドの正規表現
  local hit
  hit=$(found "$2" | head -1)
  if [ -n "$hit" ]; then decide ask "$1: ${hit:0:160}"; fi
}

# --- GitHub の共有物を変える操作 ---
ask_if "PRのマージ" 'gh pr merge'
ask_if "PRの承認" 'gh pr review( [^;&|]*)? (--approve|-a)'
ask_if "リリースの変更" 'gh release (create|edit|delete|delete-asset|upload)'
ask_if "GitHub Actionsの起動や停止" 'gh workflow (run|enable|disable)'
ask_if "リポジトリの作成や設定変更" 'gh repo (create|delete|edit|rename|archive|unarchive)'
ask_if "シークレットや変数の変更" 'gh (secret|variable) (set|delete)'
ask_if "Issueの削除" 'gh issue delete'

# gh api は、フィールド指定があると暗黙で POST になる。レビューへの返信と Markdown の表示確認は聞かない
api=$(found 'gh api' | grep -Ei -- ' (-X|--method)[ =]?(POST|PUT|PATCH|DELETE)( |$)| (-f|-F|--field|--raw-field|--input)[ =]' |
  grep -Eiv -- ' (-X|--method)[ =]?GET( |$)' || true)
api=$(grep -Ei -- ' (-X|--method)[ =]?(PUT|PATCH|DELETE)( |$)| graphql .*mutation' <<<"$api" ||
  grep -Ev -- ' graphql |/(comments|replies)["'\'']?( |$)| /?markdown( |$)' <<<"$api" || true)
api=$(grep -v 'esolveReviewThread' <<<"$api" | head -1 || true)
if [ -n "$api" ]; then decide ask "gh apiでの変更: ${api:0:160}"; fi

# --- push は、行き先と方法で分ける ---
# origin が個人リポジトリ（joe-yama）か。SSH の別名 github-personal も含む
personal_origin() {
  git -C "$dir" remote get-url origin 2>/dev/null | grep -Eq '(github\.com|github-personal)[:/]joe-yama/'
}
# コマンドの中で移動していれば、その場所で調べる。変数で移動した先は読み取れないので、ブランチでは聞かない
dir=$(get .cwd)
moved=$(found 'cd' | tail -1 | sed -E -e "s/^cd [\"']([^\"']*)[\"'].*/\1/" -e t -e 's/^cd ([^ ]*).*/\1/' -e "s#^~#$HOME#")
case "$moved" in '') ;; /*) dir=$moved ;; *) dir=$dir/$moved ;; esac

# 引用符とリダイレクトを除く。手元のフォルダへの push（動作確認用の写し）は数えない
push=$(found "(jj )?$git push" | tr -d "\"'" | sed -E 's/ [0-9]?[<>]+[^ ]*( [^ -][^ ]*)?//g' |
  grep -Ev ' push( -[^ ]+)* (\.{0,2}/|~|file:|\$[^ ]*/)| --dry-run' || true)
if [ -n "$push" ]; then
  at=$(sed -nE 's/^[^;&|]*git( -c [^ ]+)* -C ([^ ]+) .*/\2/p' <<<"$push" | head -1)
  case "$at" in '') ;; /*) dir=$at ;; *) dir=$dir/$at ;; esac
  push_if() { if grep -Eq -- "$2" <<<"$push"; then decide ask "$1: $(grep -E -- "$2" <<<"$push" | head -1 | cut -c1-160)"; fi; }
  push_if "強制push" ' (--force[^ ]*|--mirror|-[a-zA-Z]*f[a-zA-Z]*|\+[^ ]+)( |$)'
  push_if "リモートのブランチやタグの削除" ' (--deleted?|-[a-zA-Z]*d[a-zA-Z]*|:[^ ]+)( |$)'
  push_if "タグのpush" ' (--tags|--follow-tags)( |$)|refs/tags/|[ :]v[0-9]+\.'
  if ! personal_origin; then
    push_if "mainやgh-pagesへのpush" '[ :](refs/heads/)?(main|master|gh-pages)( |$)'
    # ブランチ名を書かない push は、今いるブランチで決まる
    if sed -E 's/^.* push/push/; s/ -[^ ]+//g' <<<"$push" | grep -Eq '^push( [^ ]+)?( (HEAD|@))? ?$'; then
      if [ -n "$(found "$git (checkout|switch) (main|master)")" ]; then branch=main
      elif [ -n "$(found "$git (checkout|switch) -[bBcC]")" ]; then branch='' # 新しいブランチを作ってからの push
      else branch=$(git -C "$dir" branch --show-current 2>/dev/null || true); fi
      case "$branch" in main | master | gh-pages) decide ask "${branch}へのpush: $(head -1 <<<"$push")" ;; esac
    fi
  fi
fi

# --- 元に戻せない手元の操作 ---
ask_if "未追跡ファイルの削除" "$git clean( [^;&|]*)? (-[a-zA-Z]*f[a-zA-Z]*|--force)"
ask_if "履歴の書き換え" 'git[ -]filter-(repo|branch)( [^;&|]*)? (--force|-f|--replace-text|--sensitive-data-removal|--invert-paths|--[a-z]+-filter)'
ask_if "確認なしの設定の上書き" 'chezmoi apply( [^;&|]*)? --force'

# --- 個人リポジトリへの書き込みを、会社のアカウントのまま行わない（2026-09-20 の決まり） ---
write=$(found 'gh (issue (create|comment)|pr create)' | head -1)
if [ -n "$write" ]; then
  repo=$(grep -Eo -- ' (-R|--repo)[ =][^ ]+' <<<"$write" | sed -E 's/^ [^ =]+[ =]//' || true)
  if { [ -n "$repo" ] && grep -Eq '(^|/)joe-yama/' <<<"$repo"; } || { [ -z "$repo" ] && personal_origin; }; then
    if [ "$(gh api user --jq .login 2>/dev/null || true)" != "joe-yama" ]; then
      decide ask "joe-yama以外のアカウントでの、個人リポジトリへの書き込み: ${write:0:160}"
    fi
  fi
fi

# --- allow。コマンドが1つだけのときに限る（"gh api x & rm -rf ~" を通さない） ---
plain=${cmd//2>&1/}
plain=${plain//2>\/dev\/null/}
case "$plain" in
  *[\;\&\|\<\>\`]* | *'$('* | *$'\n'*) exit 0 ;;
esac
case "$cmd" in
  'gh api '*)
    # ここまで来た書き込み（レビューへの返信など）は、auto の自動判定に任せる
    if ! grep -Eiq -- ' ((-X|--method)[ =]?(POST|PUT|PATCH|DELETE)|-f|-F|--field|--raw-field|--input)' <<<"$cmd"; then
      decide allow "gh apiの読み取り"
    fi
    ;;
  'op account list' | 'op whoami' | 'op --version')
    decide allow "opの状態確認。秘密は出力しない"
    ;;
  'op inject -i '"$HOME"'/.claude/.env -o '*)
    # 入力は決まったテンプレートだけ。画面に出す指定は許可しない
    case "$cmd" in
      *'/dev/std'* | *'/dev/fd'* | *'/dev/tty'*) exit 0 ;;
    esac
    decide allow "op inject。MCPの環境変数をファイルへ書き出す"
    ;;
esac
exit 0
