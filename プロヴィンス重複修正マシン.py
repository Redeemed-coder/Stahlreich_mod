import os
import re

# ▼ 1. ご自身のModフォルダのパス（スクリプトと同じ場所なら自動取得）
MOD_DIR = os.path.dirname(os.path.abspath(__file__))

# ▼ 2. HOI4ゲーム本体（バニラ）のインストールフォルダ
VANILLA_DIR = r"C:\Program Files (x86)\Steam\steamapps\common\Hearts of Iron IV"

# ▼ 3. 境界線となるステートID（このIDより大きいステートが優先されます）
VANILLA_MAX_STATE_ID = 1082

# ▼ 4. 【オプション】移動したプロヴィンスに Victory Points (VP) がある場合、新ステートへ自動移動するか
MOVE_VICTORY_POINTS = True

MOD_STATES_DIR = os.path.join(MOD_DIR, "history", "states")
VANILLA_STATES_DIR = os.path.join(VANILLA_DIR, "history", "states")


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
    """テキスト内の provinces = { ... } からプロヴィンスIDのリストを抽出"""
    match = re.search(r'provinces\s*=\s*\{([^}]*)\}', text, re.DOTALL)
    if not match:
        return []
    clean_text = re.sub(r'#.*', '', match.group(1))
    return [int(x) for x in re.findall(r'\d+', clean_text)]


def remove_vp_from_content(content, target_provs):
    """指定プロヴィンスの victory_points = { id val } を抽出し、テキストから削除する"""
    extracted_vps = []

    def replacer(match):
        prov_id = int(match.group(1))
        vp_val = match.group(2)
        if prov_id in target_provs:
            extracted_vps.append((prov_id, vp_val))
            return ""
        return match.group(0)

    new_content = re.sub(
        r'[ \t]*victory_points\s*=\s*\{\s*(\d+)\s+(\d+)\s*\}[ \t]*\r?\n?',
        replacer,
        content
    )
    return new_content, extracted_vps


def add_vp_to_content(content, vps):
    """history = { ... } ブロック内に victory_points を追記する"""
    if not vps:
        return content
    vp_lines = "".join(f"\t\tvictory_points = {{ {pid} {val} }}\n" for pid, val in vps)
    new_content, count = re.subn(
        r'(history\s*=\s*\{\s*\r?\n)',
        rf'\1{vp_lines}',
        content,
        count=1
    )
    return new_content if count > 0 else content


def scan_states_dir(directory, is_mod):
    """フォルダ内のステートファイルをスキャンして {state_id: info} を返す"""
    result = {}
    if not os.path.exists(directory):
        return result
    for f in os.listdir(directory):
        if not f.endswith(".txt"):
            continue
        path = os.path.join(directory, f)
        with open(path, "r", encoding="utf-8-sig", errors="ignore") as fp:
            content = fp.read()
        id_match = re.search(r'\bid\s*=\s*(\d+)', content)
        if id_match:
            state_id = int(id_match.group(1))
            result[state_id] = {
                "filename": f,
                "is_mod": is_mod,
                "content": content,
                "provinces": extract_provinces(content)
            }
    return result


def main():
    os.makedirs(MOD_STATES_DIR, exist_ok=True)
    replaced = get_replace_paths(MOD_DIR)
    ignore_vanilla_states = "history/states" in replaced

    # 1. バニラとModのステートを読み込み（Mod側を優先）
    vanilla_states = {} if ignore_vanilla_states else scan_states_dir(VANILLA_STATES_DIR, is_mod=False)
    mod_states = scan_states_dir(MOD_STATES_DIR, is_mod=True)

    states = {}
    for state_id in set(vanilla_states.keys()) | set(mod_states.keys()):
        info = mod_states[state_id] if state_id in mod_states else vanilla_states[state_id]
        states[state_id] = {
            "filename": info["filename"],
            "is_mod": info["is_mod"],
            "content": info["content"],
            "provinces": info["provinces"],
            "new_provinces": list(info["provinces"])
        }

    # 2. 1083以降のステート（新規ステート）のプロヴィンスを先に確保
    new_state_provs = {}  # prov_id -> state_id (1083以降のみ)
    for state_id, data in sorted(states.items()):
        if state_id > VANILLA_MAX_STATE_ID:
            for p in data["provinces"]:
                if p in new_state_provs and new_state_provs[p] != state_id:
                    print(f"[警告] {VANILLA_MAX_STATE_ID + 1}以降のステート同士で Province {p} が重複しています (State {new_state_provs[p]} と State {state_id})")
                else:
                    new_state_provs[p] = state_id

    # 3. 1082以前のステートから、1083以降と被っているプロヴィンスを削除
    stolen_vps_by_target = {sid: [] for sid in states}

    for state_id, data in sorted(states.items()):
        if state_id > VANILLA_MAX_STATE_ID:
            continue

        kept_provs = []
        removed_provs = set()

        for p in data["provinces"]:
            if p in new_state_provs:
                owner_id = new_state_provs[p]
                removed_provs.add(p)
                print(f"[重複修正] Province {p}: State {state_id} ({data['filename']}) -> State {owner_id} へ移動")
            else:
                kept_provs.append(p)

        data["new_provinces"] = kept_provs

        # VPの移動処理
        if removed_provs and MOVE_VICTORY_POINTS:
            updated_content, extracted_vps = remove_vp_from_content(data["content"], removed_provs)
            data["content"] = updated_content
            for pid, val in extracted_vps:
                target_sid = new_state_provs[pid]
                stolen_vps_by_target[target_sid].append((pid, val))
                print(f"  └ [VP移動] Province {pid} (VP: {val}) を State {target_sid} へ移動")

    # 4. 変更があったステートファイルを保存
    updated_count = 0
    for state_id, data in sorted(states.items()):
        provs_changed = (data["new_provinces"] != data["provinces"])
        vps_to_add = stolen_vps_by_target[state_id]

        if not provs_changed and not vps_to_add:
            continue

        new_content = data["content"]

        # provinces={ ... } ブロックの置換
        if provs_changed:
            sorted_provs = sorted(data["new_provinces"])
            prov_str = " ".join(map(str, sorted_provs))
            new_block = f"provinces={{\n\t\t{prov_str}\n\t}}"
            new_content = re.sub(
                r'provinces\s*=\s*\{[^}]*\}',
                new_block,
                new_content,
                count=1,
                flags=re.DOTALL
            )

        # 移動してきたVPの追記
        if vps_to_add:
            new_content = add_vp_to_content(new_content, vps_to_add)

        out_path = os.path.join(MOD_STATES_DIR, data["filename"])
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        if len(data["new_provinces"]) == 0:
            print(f"[警告/空ステート] {data['filename']} のプロヴィンスが0個になりました")
        else:
            status = "新規コピー＆更新" if not data["is_mod"] else "上書き更新"
            print(f"[{status}] {data['filename']} ({len(data['provinces'])} -> {len(data['new_provinces'])} provs)")
        updated_count += 1

    print(f"\n完了！ 合計 {updated_count} 個のステートファイルを更新しました。")


if __name__ == "__main__":
    main()
