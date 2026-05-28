"""
多模态识别层 - 调用 GPT-4o / 豆包4V 从图片提取调色特征

核心: 强制输出结构化 JSON，而非自然语言，从而消除参数幻觉
"""
import json
import base64
import logging
from pathlib import Path
from openai import OpenAI
from backend.config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个专业的照片调色分析引擎。你的任务是分析照片的视觉特征并输出精确的结构化JSON。

## 规则
1. 你必须严格输出JSON，不得包含任何其他文字
2. 所有参数值必须是你从图片中观察到的实际表现，不得猜测
3. 参数范围: brightness/contrast等高光阴影类 -100~100; grain/fade 0~100
4. image_type只能是: portrait(人像), food(美食), landscape(风景), night_city(夜景城市), street(街拍), indoor(室内), other(其他)
5. dominant_colors使用中文描述
6. style_tags使用常见修图风格标签

## 输出JSON格式
{
  "features": {
    "brightness": 0,
    "contrast": 0,
    "highlights": 0,
    "shadows": 0,
    "whites": 0,
    "blacks": 0,
    "color_temp": 0,
    "tint": 0,
    "saturation": 0,
    "vibrance": 0,
    "texture": 0,
    "clarity": 0,
    "dehaze": 0,
    "grain": 0,
    "fade": 0,
    "vignette": 0,
    "sharpness": 0,
    "image_type": "portrait",
    "dominant_colors": ["暖白", "淡粉"],
    "style_tags": ["ins风", "低饱和"]
  },
  "description": "这是一张暖色调的自然光人像自拍，整体偏亮，肤色偏粉",
  "problems": ["整体偏暗-2EV", "面部油光", "肤色偏黄"],
  "suggested_style": "清透奶油肌"
}

## 分析维度参考
- 亮度: 很暗(-40) 偏暗(-15) 正常(0) 偏亮(15) 过曝(40)
- 色温: 很冷(-30) 偏冷(-10) 中性(0) 偏暖(10) 很暖(30)
- 饱和度: 黑白(-100) 低饱和(-30) 正常(0) 高饱和(20) 过饱和(50)
- 对比度: 很平(-25) 偏软(-10) 正常(0) 偏硬(15) 很硬(35)
- 颗粒: 无颗粒(0) 轻微(8) 明显(20) 很重(40)

## 风格标签参考
人像: 清透奶油肌, 自然原生, 韩系水光, ins冷白, 日系清新, 港风复古, 高级灰, 糖水片, 元气少女
风景: 电影感, 青橙调, 日系蓝, 赛博朋克, 水墨风, 宫崎骏风
美食: 暖调美食, 暗调质感, 奶茶色系, 日系清新
夜景: 赛博霓虹, 黑金调, 蓝调时刻, 烟花夜景"""


def encode_image(image_path: str) -> str:
    """将图片编码为 base64"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def get_openai_client() -> OpenAI:
    """获取 OpenAI 客户端"""
    return OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )


def analyze_image_openai(image_path: str) -> dict:
    """使用 GPT-4o 分析图片"""
    client = get_openai_client()
    ext = Path(image_path).suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".webp": "image/webp",
                ".bmp": "image/bmp", ".gif": "image/gif"}
    mime_type = mime_map.get(ext, "image/jpeg")

    image_b64 = encode_image(image_path)

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_b64}",
                            "detail": "high",
                        },
                    },
                    {
                        "type": "text",
                        "text": "请分析这张照片的调色特征，严格按照JSON格式输出。重点关注整体光影、色彩倾向、颗粒感和风格特征。",
                    },
                ],
            },
        ],
        max_tokens=2000,
        temperature=0.1,
    )

    raw = response.choices[0].message.content.strip()

    # 清理可能的 markdown 代码块
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:]) if len(lines) > 1 else raw
    if raw.endswith("```"):
        raw = raw[:-3].strip()
    if raw.startswith("json"):
        raw = raw[4:].strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败, 原始响应: {raw[:500]}")
        raise ValueError(f"多模态模型返回非JSON: {e}")


def analyze_image_doubao(image_path: str) -> dict:
    """使用豆包4V分析图片（兼容OpenAI SDK）"""
    client = OpenAI(
        api_key=settings.DOUBAO_API_KEY,
        base_url="https://ark.cn-beijing.volces.com/api/v3",
    )
    ext = Path(image_path).suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".webp": "image/webp"}
    mime_type = mime_map.get(ext, "image/jpeg")

    image_b64 = encode_image(image_path)

    response = client.chat.completions.create(
        model=settings.DOUBAO_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_b64}",
                        },
                    },
                    {"type": "text", "text": "请分析这张照片的调色特征"},
                ],
            },
        ],
        max_tokens=2000,
        temperature=0.1,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw
    if raw.endswith("```"):
        raw = raw[:-3].strip()
    if raw.startswith("json"):
        raw = raw[4:].strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error(f"豆包JSON解析失败: {raw[:300]}")
        raise ValueError(f"豆包模型返回非JSON: {e}")


def analyze_image(image_path: str) -> dict:
    """统一入口: 根据配置选择多模态提供商"""
    Path(image_path).resolve()

    if not settings.OPENAI_API_KEY and not settings.DOUBAO_API_KEY:
        raise RuntimeError(
            "未配置任何多模态API Key。请在 .env 中设置 OPENAI_API_KEY 或 DOUBAO_API_KEY"
        )

    if settings.VISION_PROVIDER == "doubao" and settings.DOUBAO_API_KEY:
        logger.info(f"使用豆包4V分析: {Path(image_path).name}")
        return analyze_image_doubao(image_path)
    elif settings.OPENAI_API_KEY:
        logger.info(f"使用GPT-4o分析: {Path(image_path).name}")
        return analyze_image_openai(image_path)
    elif settings.DOUBAO_API_KEY:
        logger.info(f"回退到豆包4V: {Path(image_path).name}")
        return analyze_image_doubao(image_path)
    else:
        raise RuntimeError("未找到可用的多模态API密钥")


def extract_feature_vector(features: dict) -> list[float]:
    """
    从多模态识别结果提取19维匹配向量
    顺序: brightness, contrast, highlights, shadows, whites, blacks,
          color_temp, tint, saturation, vibrance, texture, clarity,
          dehaze, grain, fade, vignette, sharpness, skin_smooth=0, skin_whiten=0
    """
    keys = [
        "brightness", "contrast", "highlights", "shadows",
        "whites", "blacks", "color_temp", "tint",
        "saturation", "vibrance", "texture", "clarity",
        "dehaze", "grain", "fade", "vignette", "sharpness",
    ]
    vec = [float(features.get(k, 0)) for k in keys]
    # 补充人像特有两个维度的占位值
    vec.append(0.0)  # skin_smooth
    vec.append(0.0)  # skin_whiten
    return vec
