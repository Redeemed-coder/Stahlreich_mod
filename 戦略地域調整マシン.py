import os
import re
from collections import Counter

# ▼ 実行モードを選択してください
# "state"  : ステート基準の同期と、FOLLOW_STATE だけを実行（MERGE_REGIONSは無視）
# "region" : MERGE_REGIONS（リージョン合併）だけを実行（ステート分割やFOLLOW_STATEは無視）
# "both"   : 両方を順番に実行
MODE = "state"

# ▼ 1. ご自身のModフォルダのパス（スクリプトと同じ場所なら自動で取得）
MOD_DIR = os.path.dirname(os.path.abspath(__file__))

# ▼ 2. HOI4ゲーム本体（バニラ）のインストールフォルダ
VANILLA_DIR = r"C:\Program Files (x86)\Steam\steamapps\common\Hearts of Iron IV"

# ▼ 3. 【ステート個別指定】「移動させたいステートID: 合わせたい先のステートID」
FOLLOW_STATE = {
    1261: 1260,  
}

# ▼ 4. 【リージョン合併】「吸収されて消えるリージョンID: 統合先のリージョンID」
MERGE_REGIONS = {
    257: 258,  
}

MOD_STATES_DIR = os.path.join(MOD_DIR, "history", "states")
VANILLA_STATES_DIR = os.path.join(VANILLA_DIR, "history", "states")

MOD_REGIONS_DIR = os.path.join(MOD_DIR, "map", "strategicregions")
VANILLA_REGIONS_DIR = os.path.join(VANILLA_DIR, "map", "strategicregions")


def get_replace_paths(mod_dir):
    desc_path = os.path.join(mod_dir, "descriptor.mod")
    replaced = set()
    if os.path.exists(desc_path):
        with open(desc_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()
        for m in re.findall(r'replace_path\s*=\s*"([^"]+)"', content):
            replaced.add(m.strip("/\\").replace("\\", "/"))
    return replaced


def extract_provinces(text):
    match = re.search(r'provinces\s*=\s*\{([^}]*)\}', text, re.DOTALL)
    if not match:
        return []
    clean_text = re.sub(r'#.*', '', match.group(1))
    return [int(x) for x in re.findall(r'\d+', clean_text)]


def load_files_with_override(vanilla_dir, mod_dir, ignore_vanilla=False):
    file_map = {}
    if not ignore_vanilla and os.path.exists(vanilla_dir):
        for f in os.listdir(vanilla_dir):
            if f.endswith(".txt"):
                file_map[f] = {"path": os.path.join(vanilla_dir, f), "is_mod": False}
    if os.path.exists(mod_dir):
        for f in os.listdir(mod_dir):
            if f.endswith(".txt"):
                file_map[f] = {"path": os.path.join(mod_dir, f), "is_mod": True}
    return file_map


def resolve_chain(mapping, key):
    visited = set()
    curr = key
    while curr in mapping and curr not in visited:
        visited.add(curr)
        curr = mapping[curr]
    return curr


def main():
    if MODE not in ("state", "region", "both"):
        print(f"[エラー] MODE の指定が正しくありません: {MODE}")
        return

    print(f"=== 実行モード: {MODE} ===")
    os.makedirs(MOD_REGIONS_DIR, exist_ok=True)
    replaced = get_replace_paths(MOD_DIR)

    ignore_vanilla_states = "history/states" in replaced
    ignore_vanilla_regions = "map/strategicregions" in replaced

    # 1. 全戦略地域読み込み
    region_files = load_files_with_override(VANILLA_REGIONS_DIR, MOD_REGIONS_DIR, ignore_vanilla_regions)
    regions = {}
    prov_to_region = {}
    for filename, info in region_files.items():
        with open(info["path"], "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()
        id_match = re.search(r'\bid\s*=\s*(\d+)', content)
        if id_match:
            reg_id = int(id_match.group(1))
            provs = extract_provinces(content)
            regions[reg_id] = {
                "filename": filename,
                "is_mod": info["is_mod"],
                "content": content,
                "provinces": set(provs)
            }
            for p in provs:
                prov_to_region[p] = reg_id

    new_region_provs = {reg_id: set() for reg_id in regions}

    # --- 処理A: ステート基準の同期 ("state" または "both") ---
    if MODE in ("state", "both"):
        state_files = load_files_with_override(VANILLA_STATES_DIR, MOD_STATES_DIR, ignore_vanilla_states)
        states = {}
        for filename, info in state_files.items():
            with open(info["path"], "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read()
            id_match = re.search(r'\bid\s*=\s*(\d+)', content)
            if id_match:
                state_id = int(id_match.group(1))
                states[state_id] = extract_provinces(content)

        state_target_region = {}
        for state_id, provs in states.items():
            if not provs:
                continue
            reg_counts = Counter(prov_to_region[p] for p in provs if p in prov_to_region)
            if reg_counts:
                state_target_region[state_id] = reg_counts.most_common(1)[0][0]

        for src_state in FOLLOW_STATE:
            dst_state = resolve_chain(FOLLOW_STATE, src_state)
            if dst_state in state_target_region:
                state_target_region[src_state] = state_target_region[dst_state]
                print(f"[ステート移動] State {src_state} -> State {dst_state} の Region {state_target_region[dst_state]} へ")
            else:
                print(f"[警告] 指定先の State {dst_state} の戦略地域が見つかりません")

        all_state_provs = set(p for provs in states.values() for p in provs)
        for reg_id, data in regions.items():
            for p in data["provinces"]:
                if p not in all_state_provs:
                    new_region_provs[reg_id].add(p)

        for state_id, provs in states.items():
            if state_id in state_target_region:
                new_region_provs[state_target_region[state_id]].update(provs)
            elif provs:
                print(f"[警告] State {state_id} のプロヴィンスはどの戦略地域にも属していません: {provs}")
    else:
        # "region" 単独モードの場合は現在のリージョン構成をそのままベースにする
        for reg_id, data in regions.items():
            new_region_provs[reg_id] = set(data["provinces"])

    # --- 処理B: リージョン合併 ("region" または "both") ---
    if MODE in ("region", "both"):
        merged_provs = {reg_id: set() for reg_id in regions}
        for src_reg in MERGE_REGIONS:
            dst_reg = resolve_chain(MERGE_REGIONS, src_reg)
            if dst_reg in regions:
                print(f"[リージョン合併] Region {src_reg} を Region {dst_reg} に統合します")
            else:
                print(f"[警告] 合併先の Region {dst_reg} が見つかりません")

        for reg_id, provs in new_region_provs.items():
            final_reg = resolve_chain(MERGE_REGIONS, reg_id)
            merged_provs[final_reg].update(provs)
        new_region_provs = merged_provs

    # --- 結果の保存 ---
    updated_count = 0
    for reg_id, data in regions.items():
        sorted_provs = sorted(list(new_region_provs[reg_id]))
        if set(sorted_provs) == data["provinces"]:
            continue

        prov_str = " ".join(map(str, sorted_provs))
        new_block = f"provinces={{\n\t\t{prov_str}\n\t}}"
        new_content = re.sub(
            r'provinces\s*=\s*\{[^}]*\}',
            new_block,
            data["content"],
            count=1,
            flags=re.DOTALL
        )

        out_path = os.path.join(MOD_REGIONS_DIR, data["filename"])
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        if len(sorted_provs) == 0:
            print(f"[空ファイル化（無効化）] {data['filename']} (すべてのプロヴィンスを統合先へ移動)")
        else:
            status = "新規コピー＆更新" if not data["is_mod"] else "上書き更新"
            print(f"[{status}] {data['filename']} ({len(data['provinces'])} -> {len(sorted_provs)} provs)")
        updated_count += 1

    print(f"\n完了！ 合計 {updated_count} 個の戦略地域を更新しました。")


if __name__ == "__main__":
    main()
