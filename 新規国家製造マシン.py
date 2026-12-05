import os
import re

# ▼ 1. ご自身のModフォルダ（スクリプトと同じ場所なら自動取得）
MOD_DIR = os.path.dirname(os.path.abspath(__file__))

# ▼ 2. HOI4ゲーム本体（バニラ）のインストールフォルダ
VANILLA_DIR = r"C:\Program Files (x86)\Steam\steamapps\common\Hearts of Iron IV"

# ▼ 3. 【上書き設定】True にすると、既に同じタグが存在しても新しい設定で上書き更新します
FORCE_OVERWRITE = True

# ▼ 4. 【ここを書き換えて実行】作成・更新したい国家のデータ
NEW_COUNTRY = {
    "tag": "CAD",                          # 3文字の国家タグ（大文字）
    "file_name": "Central Asian Military District",             # ファイル名・内部英語名（半角英数字・スペース可）
    "color": (138, 60, 60),              # RGBカラー (R, G, B)
    "graphical_culture": "western_european_gfx",
    "graphical_culture_2d": "western_european_2d",
    "capital_state": 586,                 # 首都にするステートID（不要なら None）
    "ruling_party": "despotism",             # 初期与党 (democratic / fascism / communism / neutrality)
    
    # 日本語ローカライゼーション用
    "name_jp": "中央アジア軍管区",
    "adj_jp": "中央アジア",
}

TAG_FILE_REL = os.path.join("common", "country_tags", "00_countries.txt")
COLORS_FILE_REL = os.path.join("common", "countries", "colors.txt")
LOC_JP_REL = os.path.join("localisation", "japanese", "countries_l_japanese.yml")


def ensure_mod_file_from_vanilla(rel_path, is_yml=False):
    mod_path = os.path.join(MOD_DIR, rel_path)
    if not os.path.exists(mod_path):
        os.makedirs(os.path.dirname(mod_path), exist_ok=True)
        vanilla_path = os.path.join(VANILLA_DIR, rel_path)
        if os.path.exists(vanilla_path):
            with open(vanilla_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read()
            encoding = "utf-8-sig" if is_yml else "utf-8"
            with open(mod_path, "w", encoding=encoding) as f:
                f.write(content)
            print(f"[バニラからコピー] {rel_path}")
        else:
            encoding = "utf-8-sig" if is_yml else "utf-8"
            default_text = "l_japanese:\n" if is_yml else ""
            with open(mod_path, "w", encoding=encoding) as f:
                f.write(default_text)
            print(f"[新規作成] {rel_path}")
    return mod_path


def main():
    tag = NEW_COUNTRY["tag"].upper()
    fname = NEW_COUNTRY["file_name"]
    r, g, b = NEW_COUNTRY["color"]
    gfx = NEW_COUNTRY["graphical_culture"]
    gfx_2d = NEW_COUNTRY["graphical_culture_2d"]
    capital = NEW_COUNTRY["capital_state"]
    party = NEW_COUNTRY["ruling_party"]
    c_name = NEW_COUNTRY["name_jp"]
    c_adj = NEW_COUNTRY["adj_jp"]

    # 1. common/country_tags/00_countries.txt
    tag_file = ensure_mod_file_from_vanilla(TAG_FILE_REL)
    with open(tag_file, "r", encoding="utf-8-sig", errors="ignore") as f:
        tag_content = f.read()

    tag_pattern = rf'^\s*{tag}\s*=.*$'
    new_tag_line = f'{tag} = "countries/{fname}.txt"'
    if re.search(tag_pattern, tag_content, re.MULTILINE):
        if FORCE_OVERWRITE:
            tag_content = re.sub(tag_pattern, new_tag_line, tag_content, count=1, flags=re.MULTILINE)
            with open(tag_file, "w", encoding="utf-8") as f:
                f.write(tag_content)
            print(f"[上書き更新] {TAG_FILE_REL} の {tag} を更新")
        else:
            print(f"[スキップ] {tag} は既に 00_countries.txt に存在します")
    else:
        with open(tag_file, "a", encoding="utf-8") as f:
            f.write(f"\n{new_tag_line}\n")
        print(f"[追記完了] {TAG_FILE_REL} に {tag} を登録")

    # 2. common/countries/colors.txt
    colors_file = ensure_mod_file_from_vanilla(COLORS_FILE_REL)
    with open(colors_file, "r", encoding="utf-8-sig", errors="ignore") as f:
        colors_content = f.read()

    color_block_pattern = rf'^\s*{tag}\s*=\s*\{{[^{{}}]*\{{[^{{}}]*\}}[^{{}}]*\{{[^{{}}]*\}}[^{{}}]*\}}'
    new_color_block = (
        f"{tag} = {{\n"
        f"\tcolor = rgb {{ {r} {g} {b} }}\n"
        f"\tcolor_ui = rgb {{ {r} {g} {b} }}\n"
        f"}}"
    )
    if re.search(rf'^\s*{tag}\s*=', colors_content, re.MULTILINE):
        if FORCE_OVERWRITE:
            colors_content = re.sub(color_block_pattern, new_color_block, colors_content, count=1, flags=re.MULTILINE | re.DOTALL)
            with open(colors_file, "w", encoding="utf-8") as f:
                f.write(colors_content)
            print(f"[上書き更新] {COLORS_FILE_REL} の RGB({r}, {g}, {b}) を更新")
        else:
            print(f"[スキップ] {tag} は既に colors.txt に存在します")
    else:
        with open(colors_file, "a", encoding="utf-8") as f:
            f.write(f"\n{new_color_block}\n")
        print(f"[追記完了] {COLORS_FILE_REL} に RGB({r}, {g}, {b}) を登録")

    # 3. common/countries/<file_name>.txt
    common_country_path = os.path.join(MOD_DIR, "common", "countries", f"{fname}.txt")
    os.makedirs(os.path.dirname(common_country_path), exist_ok=True)
    if not os.path.exists(common_country_path) or FORCE_OVERWRITE:
        common_country_text = (
            f"graphical_culture = {gfx}\n"
            f"graphical_culture_2d = {gfx_2d}\n\n"
            f"color = {{ {r} {g} {b} }}\n"
        )
        with open(common_country_path, "w", encoding="utf-8") as f:
            f.write(common_country_text)
        print(f"[作成/上書き] common/countries/{fname}.txt")
    else:
        print(f"[スキップ] common/countries/{fname}.txt は既に存在します")

    # 4. history/countries/<TAG> - <file_name>.txt
    history_country_path = os.path.join(MOD_DIR, "history", "countries", f"{tag} - {fname}.txt")
    os.makedirs(os.path.dirname(history_country_path), exist_ok=True)
    if not os.path.exists(history_country_path) or FORCE_OVERWRITE:
        cap_line = f"capital = {capital}\n\n" if capital else ""
        history_text = (
            f"{cap_line}"
            f"set_research_slots = 3\n"
            f"set_stability = 0.5\n"
            f"set_war_support = 0.5\n\n"
            f"set_technology = {{\n"
            f"\tinfantry_weapons = 1\n"
            f"}}\n\n"
            f"set_politics = {{\n"
            f"\truling_party = {party}\n"
            f"\tlast_election = \"1936.1.1\"\n"
            f"\telection_frequency = 48\n"
            f"\telections_allowed = no\n"
            f"}}\n\n"
            f"set_popularities = {{\n"
            f"\tdemocratic = 25\n"
            f"\tfascism = 25\n"
            f"\tcommunism = 25\n"
            f"\tneutrality = 25\n"
            f"}}\n"
        )
        with open(history_country_path, "w", encoding="utf-8") as f:
            f.write(history_text)
        print(f"[作成/上書き] history/countries/{tag} - {fname}.txt")
    else:
        print(f"[スキップ] history/countries/{tag} - {fname}.txt は既に存在します")

    # 5. localisation/japanese/countries_l_japanese.yml
    loc_file = ensure_mod_file_from_vanilla(LOC_JP_REL, is_yml=True)
    with open(loc_file, "r", encoding="utf-8-sig", errors="ignore") as f:
        loc_content = f.read()

    if re.search(rf'^\s*{tag}:', loc_content, re.MULTILINE):
        if FORCE_OVERWRITE:
            loc_content = re.sub(rf'^\s*{tag}:\d*\s*".*"$', f' {tag}: "{c_name}"', loc_content, flags=re.MULTILINE)
            loc_content = re.sub(rf'^\s*{tag}_DEF:\d*\s*".*"$', f' {tag}_DEF: "{c_name}"', loc_content, flags=re.MULTILINE)
            loc_content = re.sub(rf'^\s*{tag}_ADJ:\d*\s*".*"$', f' {tag}_ADJ: "{c_adj}"', loc_content, flags=re.MULTILINE)
            with open(loc_file, "w", encoding="utf-8-sig") as f:
                f.write(loc_content)
            print(f"[上書き更新] {LOC_JP_REL} の {tag} を更新")
        else:
            print(f"[スキップ] {LOC_JP_REL} には既に {tag} が登録されています")
    else:
        prefix = "" if loc_content.endswith("\n") or not loc_content else "\n"
        loc_lines = (
            f'{prefix} {tag}: "{c_name}"\n'
            f' {tag}_DEF: "{c_name}"\n'
            f' {tag}_ADJ: "{c_adj}"\n'
        )
        with open(loc_file, "a", encoding="utf-8-sig") as f:
            f.write(loc_lines)
        print(f"[追記完了] {LOC_JP_REL} に {tag} / {tag}_DEF / {tag}_ADJ を登録")

    print(f"\n完了！ 国家 [{tag}] の処理を終了しました。")


if __name__ == "__main__":
    main()
