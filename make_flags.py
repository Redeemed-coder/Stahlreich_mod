import os
from PIL import Image

# 元画像(正位置PNG)を入れるフォルダ
src_dir = "source_flags"

# HoI4の出力先とサイズ定義
targets = {
    "gfx/flags": (82, 52),
    "gfx/flags/medium": (41, 26),
    "gfx/flags/small": (10, 7),
}

for out_dir in targets:
    os.makedirs(out_dir, exist_ok=True)

for file in os.listdir(src_dir):
    if file.lower().endswith(".png"):
        base_name = os.path.splitext(file)[0]
        img = Image.open(os.path.join(src_dir, file)).convert("RGBA")
        
        for out_dir, size in targets.items():
            # 高画質リサイズ
            resized = img.resize(size, Image.Resampling.LANCZOS)
            out_path = os.path.join(out_dir, f"{base_name}.tga")
            # Pillowは標準でHoI4と同じ「左下原点・非圧縮TGA」として正しく書き出す
            resized.save(out_path, format="TGA", compression=None)
            
        print(f"生成完了: {base_name}.tga (3サイズ)")
