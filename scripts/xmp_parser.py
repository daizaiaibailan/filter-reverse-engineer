"""
Lightroom .xmp 预设文件解析器

支持的格式:
  - .xmp (Adobe XMP metadata) - Lightroom Classic / CC
  - .lrtemplate (Lightroom 4/5/6 旧格式)

用法:
    python scripts/xmp_parser.py --dir ./lr_presets --output new_presets.jsonl
    python scripts/xmp_parser.py --file preset.xmp --output single.jsonl

XMP 参数映射参考:
  crs:Exposure2012        → brightness (需要转换: 每+1.0 → 约+20)
  crs:Contrast2012        → contrast
  crs:Highlights2012      → highlights
  crs:Shadows2012         → shadows
  crs:Whites2012          → whites
  crs:Blacks2012          → blacks
  crs:Temperature         → color_temp
  crs:Tint                → tint
  crs:Saturation          → saturation
  crs:Vibrance            → vibrance
  crs:Texture             → texture
  crs:Clarity2012         → clarity
  crs:Dehaze              → dehaze
  crs:GrainAmount         → grain
  crs:PostCropVignetteAmount → vignette
  crs:Sharpness           → sharpness
"""

import os
import sys
import json
import argparse
import hashlib
from lxml import etree

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "crs": "http://ns.adobe.com/camera-raw-settings/1.0/",
}

XMP_TO_OUR_PARAMS = {
    "crs:Exposure2012": "brightness",
    "crs:Contrast2012": "contrast",
    "crs:Highlights2012": "highlights",
    "crs:Shadows2012": "shadows",
    "crs:Whites2012": "whites",
    "crs:Blacks2012": "blacks",
    "crs:Temperature": "color_temp",
    "crs:Tint": "tint",
    "crs:Saturation": "saturation",
    "crs:Vibrance": "vibrance",
    "crs:Texture": "texture",
    "crs:Clarity2012": "clarity",
    "crs:Dehaze": "dehaze",
    "crs:GrainAmount": "grain",
    "crs:PostCropVignetteAmount": "vignette",
    "crs:SharpenAmount": "sharpness",
    "crs:SharpenDetail": "sharpen_detail",
    "crs:SharpenRadius": "sharpen_radius",
}

XMP_SCALE = {
    "brightness": 1.0,
    "contrast": 1.0,
    "highlights": 1.0,
    "shadows": 1.0,
    "whites": 1.0,
    "blacks": 1.0,
    "color_temp": 2.0,
    "tint": 1.0,
    "saturation": 1.0,
    "vibrance": 1.0,
    "texture": 1.0,
    "clarity": 1.0,
    "dehaze": 1.0,
    "grain": 1.5,
    "vignette": 1.5,
    "sharpness": 1.0,
}

DEFAULT_PARAMS_JSON = {
    "brightness": 0, "contrast": 0, "highlights": 0,
    "shadows": 0, "whites": 0, "blacks": 0,
    "color_temp": 0, "tint": 0, "saturation": 0,
    "vibrance": 0, "texture": 0, "clarity": 0,
    "dehaze": 0, "grain": 0, "fade": 0,
    "vignette": 0, "sharpness": 0,
    "skin_smooth": 0, "skin_whiten": 0,
}

MATCH_VECTOR_KEYS = [
    "brightness", "contrast", "highlights", "shadows",
    "whites", "blacks", "color_temp", "tint",
    "saturation", "vibrance", "texture", "clarity",
    "dehaze", "grain", "fade", "vignette", "sharpness",
    "skin_smooth", "skin_whiten",
]


def convert_lr_value(raw_value: str, param_name: str) -> float:
    """将LR的原始值转换为我们的标准化区间[-100, 100]"""
    try:
        val = float(raw_value)
    except (ValueError, TypeError):
        return 0.0

    scale = XMP_SCALE.get(param_name, 1.0)
    normalized = val * scale

    if param_name == "color_temp":
        normalized *= 10
    elif param_name == "grain":
        normalized *= 0.6
    elif param_name == "vignette":
        normalized *= 0.5

    return round(normalized, 1)


def parse_xmp_file(filepath: str) -> dict:
    """解析单个 .xmp 文件，提取修图参数"""
    try:
        tree = etree.parse(filepath)
    except Exception as e:
        print(f"  [ERROR] 解析失败 {filepath}: {e}")
        return None

    root = tree.getroot()
    params = dict(DEFAULT_PARAMS_JSON)

    # 提取CRS参数
    descriptions = root.findall(".//rdf:Description", NS)
    for desc in descriptions:
        for key, value in desc.attrib.items():
            if key.startswith("{http://ns.adobe.com/camera-raw-settings/1.0/}"):
                short_key = key.replace(
                    "{http://ns.adobe.com/camera-raw-settings/1.0/}", "crs:"
                )
                if short_key in XMP_TO_OUR_PARAMS:
                    param_name = XMP_TO_OUR_PARAMS[short_key]
                    converted = convert_lr_value(value, param_name)
                    params[param_name] = converted

    return params


def batch_parse(directory: str) -> list[dict]:
    """批量解析目录下的所有 .xmp 文件"""
    results = []
    for fname in os.listdir(directory):
        if fname.lower().endswith(".xmp") or fname.lower().endswith(".lrtemplate"):
            filepath = os.path.join(directory, fname)
            parsed = parse_xmp_file(filepath)
            if parsed:
                style_name = os.path.splitext(fname)[0]
                preset_id = hashlib.md5(
                    json.dumps(parsed, sort_keys=True).encode()
                ).hexdigest()[:12]

                preset = {
                    "id": f"lr_{preset_id}",
                    "style_name": style_name,
                    "style_name_en": style_name,
                    "tool": "lightroom",
                    "tool_path": f"LR预设 → {style_name}",
                    "category": "unknown",
                    "tags": ["Lightroom", "导入预设"],
                    "difficulty": "intermediate",
                    "params": parsed,
                    "match_vector": [
                        parsed.get(k, 0) for k in MATCH_VECTOR_KEYS
                    ],
                    "source": f"LR预设文件: {fname}",
                }

                results.append(preset)
                print(f"  OK: {fname}")

    return results


def export_jsonl(presets: list[dict], output_path: str):
    """导出为 JSONL 格式"""
    with open(output_path, "w", encoding="utf-8") as f:
        for preset in presets:
            f.write(json.dumps(preset, ensure_ascii=False) + "\n")
    print(f"\n导出完成: {len(presets)} 条预设 → {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="解析 Lightroom .xmp 预设文件，转换为标准JSONL格式"
    )
    parser.add_argument(
        "--dir", "-d", help="包含 .xmp 文件的目录路径（批量模式）"
    )
    parser.add_argument(
        "--file", "-f", help="单个 .xmp 文件路径"
    )
    parser.add_argument(
        "--output", "-o", default="lr_imported.jsonl", help="输出 JSONL 文件路径"
    )
    args = parser.parse_args()

    if not args.dir and not args.file:
        parser.print_help()
        print("\n示例:")
        print("  python xmp_parser.py --dir ./downloads/presets --output lr_presets.jsonl")
        print("  python xmp_parser.py --file ./my_style.xmp --output single.jsonl")
        sys.exit(1)

    presets = []
    if args.file:
        parsed = parse_xmp_file(args.file)
        if parsed:
            style_name = os.path.splitext(os.path.basename(args.file))[0]
            preset_id = hashlib.md5(
                json.dumps(parsed, sort_keys=True).encode()
            ).hexdigest()[:12]
            presets.append({
                "id": f"lr_{preset_id}",
                "style_name": style_name,
                "style_name_en": style_name,
                "tool": "lightroom",
                "tool_path": f"LR预设 → {style_name}",
                "category": "unknown",
                "tags": ["Lightroom", "导入预设"],
                "difficulty": "intermediate",
                "params": parsed,
                "match_vector": [parsed.get(k, 0) for k in MATCH_VECTOR_KEYS],
                "source": f"LR预设文件: {os.path.basename(args.file)}",
            })

    if args.dir:
        print(f"扫描目录: {args.dir}")
        presets = batch_parse(args.dir)

    if presets:
        export_jsonl(presets, args.output)
    else:
        print("未找到有效预设")


if __name__ == "__main__":
    main()
