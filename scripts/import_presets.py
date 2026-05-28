"""
预设导入脚本 - 将 presets.jsonl 构建为 FAISS 向量索引

用法:
    python scripts/import_presets.py                     # 默认导入
    python scripts/import_presets.py --reset             # 重建索引
"""

import json
import os
import sys
import argparse
import pickle
import numpy as np
from tqdm import tqdm

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

DEFAULT_INPUT = os.path.join(BASE_DIR, "data", "presets.jsonl")
INDEX_PATH = os.path.join(BASE_DIR, "data", "faiss_index")
META_PATH = os.path.join(BASE_DIR, "data", "presets_meta.json")

DEFAULT_PARAM_KEYS = [
    "brightness", "contrast", "highlights", "shadows",
    "whites", "blacks", "color_temp", "tint",
    "saturation", "vibrance", "texture", "clarity",
    "dehaze", "grain", "fade", "vignette", "sharpness",
    "skin_smooth", "skin_whiten",
]

VECTOR_DIM = len(DEFAULT_PARAM_KEYS) + 1  # 19 + 1 额外维度


def extract_vector(params: dict) -> list:
    vec = []
    for key in DEFAULT_PARAM_KEYS:
        vec.append(float(params.get(key, 0.0)))
    vec.append(0.0)  # padding
    return vec


def normalize_vector(vec: list) -> list:
    """归一化到 [-1, 1]"""
    result = []
    keys = DEFAULT_PARAM_KEYS
    for i, v in enumerate(vec):
        if i >= len(keys):
            result.append(0.0)
            continue
        key = keys[i]
        if key in ("saturation", "vibrance"):
            result.append(v / 100.0)
        elif v > 0:
            result.append(min(v / 100.0, 1.0))
        else:
            result.append(max(v / 100.0, -1.0))
    return result


def load_presets(filepath: str) -> list[dict]:
    presets = []
    with open(filepath, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                preset = json.loads(line)
                preset["_line_number"] = i
                presets.append(preset)
            except json.JSONDecodeError as e:
                print(f"  [WARN] 第{i}行JSON解析失败: {e}")
    return presets


def build_faiss_index(presets: list[dict], reset: bool = False):
    """构建 FAISS 向量索引 + 元数据 JSON"""
    import faiss

    if not reset and os.path.exists(INDEX_PATH) and os.path.exists(META_PATH):
        print(f"  索引已存在，跳过 (使用 --reset 重建)")
        with open(META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)
        return len(meta)

    ids = []
    metadatas = []
    vectors = []

    skipped = 0
    for preset in tqdm(presets, desc="  导入中"):
        pid = preset.get("id", "")
        if not pid:
            skipped += 1
            continue

        params = preset.get("params", {})
        vec = extract_vector(params)
        normalized = normalize_vector(vec)

        meta = {
            "id": pid,
            "style_name": preset.get("style_name", ""),
            "style_name_en": preset.get("style_name_en", ""),
            "tool": preset.get("tool", ""),
            "tool_path": preset.get("tool_path", ""),
            "category": preset.get("category", ""),
            "difficulty": preset.get("difficulty", ""),
            "tags": preset.get("tags", []),
            "params": params,
            "source": preset.get("source", ""),
            "text_for_search": json.dumps({
                "name": preset.get("style_name", ""),
                "name_en": preset.get("style_name_en", ""),
                "tool": preset.get("tool", ""),
                "tags": preset.get("tags", []),
                "category": preset.get("category", ""),
            }, ensure_ascii=False),
        }
        ids.append(pid)
        metadatas.append(meta)
        vectors.append(normalized)

    if not vectors:
        print("  没有有效数据")
        return 0

    vecs = np.array(vectors, dtype=np.float32)
    vecs = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-10)

    dim = vecs.shape[1]
    index = faiss.IndexFlatIP(dim)  # 内积（归一化后等同余弦相似度）
    index.add(vecs)

    os.makedirs(os.path.dirname(INDEX_PATH), exist_ok=True)
    faiss.write_index(index, INDEX_PATH)
    print(f"  FAISS索引: {index.ntotal} 条 → {INDEX_PATH}")

    id_to_meta = {m["id"]: m for m in metadatas}
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(id_to_meta, f, ensure_ascii=False, indent=2)
    print(f"  元数据: {len(id_to_meta)} 条 → {META_PATH}")

    # 构建按工具分组的索引映射
    for tool_name in set(m["tool"] for m in metadatas):
        tool_ids = [m["id"] for m in metadatas if m["tool"] == tool_name]
        tool_path = INDEX_PATH + f"_{tool_name}"
        tool_meta_path = META_PATH.replace(".json", f"_{tool_name}.json")

        tool_vecs = []
        tool_metas = []
        for m in metadatas:
            if m["tool"] == tool_name:
                idx = ids.index(m["id"])
                tool_vecs.append(vectors[idx])
                tool_metas.append(m)

        if tool_vecs:
            tvecs = np.array(tool_vecs, dtype=np.float32)
            tvecs = tvecs / (np.linalg.norm(tvecs, axis=1, keepdims=True) + 1e-10)
            tindex = faiss.IndexFlatIP(dim)
            tindex.add(tvecs)
            faiss.write_index(tindex, tool_path)

            tid_to_meta = {m["id"]: m for m in tool_metas}
            with open(tool_meta_path, "w", encoding="utf-8") as f:
                json.dump(tid_to_meta, f, ensure_ascii=False, indent=2)

    print(f"  工具索引: {len(set(m['tool'] for m in metadatas))} 个")
    return len(metadatas)


def main():
    parser = argparse.ArgumentParser(description="构建 FAISS 向量索引")
    parser.add_argument("--input", "-i", default=DEFAULT_INPUT)
    parser.add_argument("--reset", "-r", action="store_true")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"错误: 找不到输入文件 {args.input}")
        sys.exit(1)

    print("=" * 60)
    print("  滤镜预设导入工具 (FAISS)")
    print("=" * 60)

    presets = load_presets(args.input)
    print(f"  读取预设: {len(presets)} 条")

    tools = set(p.get("tool", "") for p in presets)
    categories = set(p.get("category", "") for p in presets)
    print(f"  工具: {tools}")
    print(f"  类别: {categories}")

    count = build_faiss_index(presets, reset=args.reset)
    print(f"\n  构建完成: {count} 条预设索引")
    print("=" * 60)


if __name__ == "__main__":
    main()
