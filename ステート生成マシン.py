import glob
import os
import re

# ==========================================
# ★ここだけ書き換えて実行
# ==========================================
STATE_ID = 1328
MODE = "add"  # "add" = 既存プロヴィンスに追加（推奨） / "replace" = 指定したものだけに完全書き換え
FILE_NAME = "Bauchi"  # 新規作成時のみ使用（空欄なら自動で "State <ID>"）
OWNER = "NGA"  # 新規作成時のみ使用
CORES = ["NGA"]  # 新規作成時のみ使用

# 追加（または設定）したいプロヴィンスID（スペース区切り・改行OK）
PROVINCES = """
10820 13720 13712 13709 13710 13718 13725
"""
# ==========================================

STATES_DIR = os.path.join(".", "history", "states")


def find_state_files(state_id):
  """'1030-xxx.txt' でも '1030 - xxx.txt' でもIDが一致する既存ファイルを確実に探す"""
  matched = []
  pattern = re.compile(rf"^{state_id}(?:\s*-|\.txt$)")
  for filepath in glob.glob(os.path.join(STATES_DIR, "*.txt")):
    if pattern.match(os.path.basename(filepath)):
      matched.append(filepath)
  return matched


def main():
  input_provs = sorted(set(int(x) for x in re.findall(r"\d+", PROVINCES)))
  if not input_provs:
    print("エラー: プロヴィンスIDが空です。")
    return

  prov_set = set(input_provs)

  # 1. 他のステートファイルから対象プロヴィンスを自動削除（重複防止）
  for filepath in glob.glob(os.path.join(STATES_DIR, "*.txt")):
    basename = os.path.basename(filepath)
    if re.match(rf"^{STATE_ID}(?:\s*-|\.txt$)", basename):
      continue

    with open(filepath, "r", encoding="utf-8-sig") as f:
      content = f.read()

    match = re.search(r"(provinces\s*=\s*\{)([^}]*)(\})", content, re.DOTALL)
    if not match:
      continue

    prefix, body, suffix = match.groups()
    old_provs = [int(x) for x in re.findall(r"\d+", body)]
    new_provs = [p for p in old_provs if p not in prov_set]

    if len(old_provs) != len(new_provs):
      new_body = "\n\t\t" + " ".join(str(p) for p in new_provs) + "\n\t"
      new_content = (
          content[: match.start()]
          + prefix
          + new_body
          + suffix
          + content[match.end() :]
      )
      with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)
      print(f"[他ステートから引き抜き] {basename}")

  # 2. すでに同じ STATE_ID のファイルが存在するかチェック（スペースあり・なし両対応）
  existing_files = find_state_files(STATE_ID)

  if existing_files:
    target_file = existing_files[0]
    with open(target_file, "r", encoding="utf-8-sig") as f:
      content = f.read()

    match = re.search(r"(provinces\s*=\s*\{)([^}]*)(\})", content, re.DOTALL)
    if match:
      prefix, body, suffix = match.groups()
      current_provs = [int(x) for x in re.findall(r"\d+", body)]

      if MODE == "add":
        final_provs = sorted(set(current_provs) | prov_set)
        action_label = "既存追加完了"
      else:
        final_provs = input_provs
        action_label = "既存上書き完了"

      prov_str = " ".join(str(p) for p in final_provs)
      new_body = f"\n\t\t{prov_str}\n\t"
      new_content = (
          content[: match.start()]
          + prefix
          + new_body
          + suffix
          + content[match.end() :]
      )
      with open(target_file, "w", encoding="utf-8") as f:
        f.write(new_content)
      print(
          f"[{action_label}] {os.path.basename(target_file)} (合計プロヴィンス数:"
          f" {len(final_provs)})"
      )
    else:
      print(
          f"エラー: {os.path.basename(target_file)} 内に provinces"
          " ブロックが見つかりません。"
      )
  else:
    # 【新規ステート作成モード】
    safe_name = FILE_NAME.strip() if FILE_NAME.strip() else f"State {STATE_ID}"
    core_str = "\n".join(f"\t\tadd_core_of = {c}" for c in CORES)
    prov_str = " ".join(str(p) for p in input_provs)
    content = f"""state={{
\tid={STATE_ID}
\tname="STATE_{STATE_ID}"
\tmanpower = 100000
\tstate_category = rural

\thistory={{
\t\towner = {OWNER}
{core_str}
\t}}

\tprovinces={{
\t\t{prov_str}
\t}}
}}
"""
    out_name = f"{STATE_ID}-{safe_name}.txt"
    with open(os.path.join(STATES_DIR, out_name), "w", encoding="utf-8") as f:
      f.write(content)
    print(
        f"[新規作成完了] history/states/{out_name} (プロヴィンス数:"
        f" {len(input_provs)})"
    )


if __name__ == "__main__":
  main()
