import os
import re
from collections import Counter

# ▼ ご自身のModフォルダのパスを指定してください（例: r"C:\Users\Name\Documents\Paradox Interactive\Hearts of Iron IV\mod\my_mod"）
MOD_DIR = r"C:/Document/Paradox Interactive/Hearts of Iron IV/mod/Stahlreich_mod"

STATES_DIR = os.path.join(MOD_DIR, "history", "states")
REGIONS_DIR = os.path.join(MOD_DIR, "map", "strategicregions")

def extract_provinces(text):
    """テキスト内の provinces = { ... } からプロヴィンスIDのリストを抽出"""
    match = re.search(r'provinces\s*=\s*\{([^}]*)\}', text, re.DOTALL)
    if not match:
        return []
    # コメント(#以降)を除去してから数字を抽出
    clean_text = re.sub(r'#.*', '', match.group(1))
    return [int(x) for x in re.findall(r'\d+', clean_text)]

def main():
    # 1. 全ステートのプロヴィンスを読み込む
    states = {}
    for filename in os.listdir(STATES_DIR):
        if not filename.endswith(".txt"):
            continue
        filepath = os.path.join(STATES_DIR, filename)
        with open(filepath, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()
        
        id_match = re.search(r'\bid\s*=\s*(\d+)', content)
        if id_match:
            state_id = int(id_match.group(1))
            states[state_id] = extract_provinces(content)

    # 2. 全戦略地域のプロヴィンスを読み込む
    regions = {}
    prov_to_region = {}
    for filename in os.listdir(REGIONS_DIR):
        if not filename.endswith(".txt"):
            continue
        filepath = os.path.join(REGIONS_DIR, filename)
        with open(filepath, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()
            
        id_match = re.search(r'\bid\s*=\s*(\d+)', content)
        if id_match:
            reg_id = int(id_match.group(1))
            provs = extract_provinces(content)
            regions[reg_id] = {
                "filename": filename,
                "filepath": filepath,
                "content": content,
                "provinces": set(provs)
            }
            for p in provs:
                prov_to_region[p] = reg_id

    # 3. ステートごとに「所属すべき戦略地域」を多数決で決定し、再割り当て
    new_region_provs = {reg_id: set() for reg_id in regions}
    
    # 元々どのステートにも属していないプロヴィンス（海や湖など）は元の地域を維持
    all_state_provs = set(p for provs in states.values() for p in provs)
    for reg_id, data in regions.items():
        for p in data["provinces"]:
            if p not in all_state_provs:
                new_region_provs[reg_id].add(p)

    # ステート内のプロヴィンスを統一
    for state_id, provs in states.items():
        if not provs:
            continue
        # ステート内の各プロヴィンスが現在属している地域をカウント
        reg_counts = Counter(prov_to_region[p] for p in provs if p in prov_to_region)
        if reg_counts:
            target_reg = reg_counts.most_common(1)[0][0]
            new_region_provs[target_reg].update(provs)
        else:
            print(f"[警告] State {state_id} のプロヴィンスはどの戦略地域にも属していません: {provs}")

    # 4. ファイルを安全に上書き（provinces={ ... } の中身だけを置換）
    updated_count = 0
    for reg_id, data in regions.items():
        sorted_provs = sorted(list(new_region_provs[reg_id]))
        if set(sorted_provs) == data["provinces"]:
            continue  # 変更がなければスキップ

        prov_str = " ".join(map(str, sorted_provs))
        new_block = f"provinces={{\n\t\t{prov_str}\n\t}}"
        
        new_content = re.sub(
            r'provinces\s*=\s*\{[^}]*\}',
            new_block,
            data["content"],
            count=1,
            flags=re.DOTALL
        )
        
        with open(data["filepath"], "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"[更新] {data['filename']} (プロヴィンス数: {len(data['provinces'])} -> {len(sorted_provs)})")
        updated_count += 1

    print(f"\n完了！ {updated_count} 個の戦略地域ファイルを更新しました。")

if __name__ == "__main__":
    main()
