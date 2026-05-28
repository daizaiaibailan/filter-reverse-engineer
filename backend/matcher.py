"""
匹配引擎 - 基于标签和文本特征的匹配
"""
import json
import logging
import os
import numpy as np
from typing import Optional
from backend.config import settings
from backend.models import MatchedPreset

logger = logging.getLogger(__name__)

PARAM_KEYS = [
    "brightness", "contrast", "highlights", "shadows",
    "whites", "blacks", "color_temp", "tint",
    "saturation", "vibrance", "texture", "clarity",
    "dehaze", "grain", "fade", "vignette", "sharpness",
    "skin_smooth", "skin_whiten",
]

_meta_cache = {}


def _get_paths(tool_filter: Optional[str] = None) -> tuple:
    base = settings.FAISS_INDEX_PATH
    meta_base = settings.PRESETS_META_PATH
    if tool_filter:
        return (f"{base}_{tool_filter}", f"{meta_base.replace('.json', '')}_{tool_filter}.json")
    return (base, meta_base)


def _load_meta(meta_path: str) -> dict:
    if meta_path not in _meta_cache:
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                _meta_cache[meta_path] = json.load(f)
        else:
            _meta_cache[meta_path] = {}
    return _meta_cache[meta_path]


def _score_preset(
    preset: dict,
    diagnosis: dict,
    feature_vector: list[float],
    style_preference: Optional[str] = None,
    prefer_vector: bool = True,
) -> float:
    """对单个预设评分"""
    feats = diagnosis.get("features", {})
    score = 0.0

    # 1. 分类匹配 (最高20分)
    if feats.get("image_type") == preset.get("category"):
        score += 20.0
    elif feats.get("image_type") and preset.get("category"):
        cat_map = {
            "portrait": ["portrait", "portrait_group", "baby", "wedding"],
            "food": ["food"],
            "landscape": ["landscape", "nature"],
            "night_city": ["night_city", "night_sky"],
            "street": ["street"],
            "indoor": ["indoor"],
        }
        for related in cat_map.get(feats["image_type"], []):
            if preset.get("category") == related:
                score += 10.0
                break

    # 2. 风格标签匹配 (最高30分)
    style_tags = set(tag.lower() for tag in feats.get("style_tags", []))
    preset_tags = set(tag.lower() for tag in preset.get("tags", []))
    preset_name = preset.get("style_name", "") + preset.get("style_name_en", "")
    preset_name_lower = preset_name.lower()

    matches = 0
    for tag in style_tags:
        if any(tag in pt for pt in preset_tags):
            matches += 1
        elif tag in preset_name_lower:
            matches += 1

    if matches > 0:
        score += min(matches * 10, 30)

    # 3. 描述关键词匹配 (最高20分)
    descriptions = diagnosis.get("description", "") + " " + diagnosis.get("suggested_style", "")
    desc_lower = descriptions.lower()

    keyword_map = {
        "清透": 5, "奶油": 5, "自然": 5, "韩系": 5, "日系": 5,
        "复古": 5, "胶片": 5, "高级": 5, "冷白": 5, "暖调": 5,
        "暗调": 5, "清新": 5, "赛博": 5, "霓虹": 5, "港风": 5,
        "电影": 5, "黑白": 5, "文艺": 5, "少女": 5, "元气": 5,
        "水光": 5, "磨皮": 3, "锐化": 3, "颗粒": 3,
    }
    for kw, pts in keyword_map.items():
        if kw in desc_lower or kw in preset_name_lower:
            score += pts
            if score >= 20:
                break
    score = min(score, score if score < 20 else 20)

    # 4. 颜色描述匹配 (最高10分)
    colors = set(c.lower() for c in feats.get("dominant_colors", []))
    color_map = {
        "暖": ["暖调", "暖色", "橘", "黄", "金"],
        "冷": ["冷调", "冷白", "蓝", "冷色调"],
        "白": ["显白", "奶白", "冷白", "白皮", "纯白"],
        "粉": ["粉嫩", "粉色", "粉调", "初恋"],
        "蓝": ["蓝调", "蔚蓝", "深海", "忧郁"],
        "黄": ["暖调", "暖色", "金黄", "落日"],
        "绿": ["草木", "森林", "自然"],
        "黑": ["黑金", "黑白", "暗调"],
    }
    for c in colors:
        for kw in color_map.get(c, [c]):
            if kw in preset_name_lower or any(kw in t.lower() for t in preset_tags):
                score += 5
                break

    # 5. 数值向量匹配 (如果豆包返回了有效值才加权)
    if prefer_vector:
        vec_values = [v for v in feature_vector if v != 0.0]
        if len(vec_values) >= 3:  # 至少3个非零值才可信
            preset_params = preset.get("params", {})
            preset_vec = [float(preset_params.get(k, 0)) for k in PARAM_KEYS[:len(feature_vector)]]
            if len(feature_vector) > len(preset_vec):
                feature_vector_trimmed = feature_vector[:len(preset_vec)]
            else:
                feature_vector_trimmed = feature_vector

            if preset_vec and feature_vector_trimmed:
                a = np.array(feature_vector_trimmed)
                b = np.array(preset_vec)
                a_norm = np.linalg.norm(a) + 1e-10
                b_norm = np.linalg.norm(b) + 1e-10
                if b_norm > 0:
                    cos_sim = np.dot(a, b) / (a_norm * b_norm)
                    score += max(0, cos_sim) * 20

    # 6. 风格偏好加分 (最高15分)
    if style_preference:
        style_map = {
            "natural": ["自然", "原生", "日常", "素颜"],
            "korean": ["韩系", "水光", "韩妆"],
            "japanese": ["日系", "清新", "日杂", "透明"],
            "vintage": ["复古", "胶片", "港风", "文艺"],
            "film": ["胶片", "电影", "宽银幕", "Portra"],
            "cyberpunk": ["赛博", "霓虹", "蓝紫", "科幻"],
        }
        boost_kw = style_map.get(style_preference, [])
        tags_str = " ".join(preset.get("tags", []))
        name_str = f"{preset.get('style_name','')} {preset.get('style_name_en','')}"
        if any(kw in tags_str + name_str for kw in boost_kw):
            score += 15.0

    return score


def match_all(
    feature_vector: list[float],
    diagnosis: dict,
    tool_filter: Optional[str] = None,
    style_preference: Optional[str] = None,
    top_k: int = 3,
) -> list[MatchedPreset]:
    """基于标签+分类+描述的综合匹配"""
    logger.info(f"匹配: tool={tool_filter}, style={style_preference}, k={top_k}")

    _, meta_path = _get_paths(None)
    meta_dict = _load_meta(meta_path)

    if not meta_dict:
        logger.warning("元数据为空")
        return []

    # 评分所有预设
    scored = []
    for pid, preset in meta_dict.items():
        if tool_filter and preset.get("tool") != tool_filter:
            continue
        score = _score_preset(preset, diagnosis, feature_vector, style_preference)
        if score > 0:
            scored.append((pid, preset, score))

    # 按分数降序排序
    scored.sort(key=lambda x: x[2], reverse=True)
    top = scored[:top_k]

    if not top:
        logger.warning("无匹配结果")

    results = []
    for rank, (pid, preset, score) in enumerate(top, 1):
        # 归一化分数到0~1
        max_score = max(s[2] for s in scored) if scored else 100
        normalized = score / max(max_score, 1.0)
        results.append(MatchedPreset(
            rank=rank,
            preset_id=pid,
            style_name=preset.get("style_name", ""),
            style_name_en=preset.get("style_name_en", ""),
            tool=preset.get("tool", ""),
            tool_path=preset.get("tool_path", ""),
            category=preset.get("category", ""),
            difficulty=preset.get("difficulty", "beginner"),
            tags=preset.get("tags", []),
            params=preset.get("params", {}),
            match_score=round(normalized, 4),
            source=preset.get("source", ""),
        ))
    return results


def get_preset_detail(preset_id: str) -> Optional[dict]:
    _, meta_path = _get_paths(None)
    meta_dict = _load_meta(meta_path)
    if preset_id not in meta_dict:
        return None
    m = meta_dict[preset_id]
    return {
        "preset_id": m["id"],
        "style_name": m["style_name"],
        "style_name_en": m["style_name_en"],
        "tool": m["tool"],
        "tool_path": m.get("tool_path", ""),
        "category": m.get("category", ""),
        "difficulty": m.get("difficulty", ""),
        "tags": m.get("tags", []),
        "params": m.get("params", {}),
        "source": m.get("source", ""),
        "match_vector": [],
    }


def list_presets(
    tool_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
    difficulty_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[dict]]:
    _, meta_path = _get_paths(None)
    meta_dict = _load_meta(meta_path)
    results = []
    total = 0
    for pid, m in meta_dict.items():
        if category_filter and m.get("category") != category_filter:
            continue
        if difficulty_filter and m.get("difficulty") != difficulty_filter:
            continue
        if tool_filter and m.get("tool") != tool_filter:
            continue
        total += 1
        if offset <= len(results) < offset + limit:
            results.append({
                "preset_id": pid,
                "style_name": m["style_name"],
                "style_name_en": m["style_name_en"],
                "tool": m["tool"],
                "category": m.get("category", ""),
                "difficulty": m.get("difficulty", ""),
                "tags": m.get("tags", []),
                "source": m.get("source", ""),
            })
    return total, results


def get_collection_stats() -> dict:
    _, meta_path = _get_paths(None)
    meta_dict = _load_meta(meta_path)
    tools_count = {"xingtu": 0, "meitu": 0, "lightroom": 0, "vsco": 0}
    for _, m in meta_dict.items():
        t = m.get("tool", "")
        if t in tools_count:
            tools_count[t] += 1
    return {"total": len(meta_dict), "by_tool": tools_count}
