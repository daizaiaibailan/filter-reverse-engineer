"""
输出生成器 - 格式化分析结果 + 生成可下载的预设文件

生成的能力:
1. Markdown 格式的修图建议文本
2. 各工具可导入的 JSON 预设文件
3. Lightroom 兼容的 .xmp 预设
"""
import json
import logging
from datetime import datetime
from backend.models import ImageDiagnosis, MatchedPreset

logger = logging.getLogger(__name__)

TOOL_NAMES = {
    "xingtu": "醒图",
    "meitu": "美图秀秀",
    "lightroom": "Adobe Lightroom",
    "vsco": "VSCO",
}

DIFFICULTY_NAMES = {
    "beginner": "新手友好",
    "intermediate": "需要一点经验",
    "advanced": "进阶玩家",
}


def generate_markdown_report(
    diagnosis: ImageDiagnosis,
    matches: list[MatchedPreset],
) -> str:
    """生成标准化 Markdown 修图建议报告"""
    feats = diagnosis.features
    lines = []

    lines.append(f"# 📸 滤镜反向工程结果")
    lines.append(f"*分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}*")
    lines.append("")

    # 图片诊断
    lines.append("## 🔍 图片分析")
    lines.append(f"**类型**: {feats.image_type}")
    lines.append(f"**描述**: {diagnosis.description}")
    lines.append(f"**主色调**: {', '.join(feats.dominant_colors)}")
    if diagnosis.problems:
        lines.append(f"**特征**: {', '.join(diagnosis.problems)}")
    if feats.style_tags:
        lines.append(f"**风格标签**: {', '.join(feats.style_tags)}")
    lines.append(f"**推荐风格**: {diagnosis.suggested_style}")
    lines.append("")

    # 匹配结果
    lines.append("## 🎯 匹配结果")
    lines.append(f"共匹配到 **{len(matches)}** 个相似预设，按匹配度排序：")
    lines.append("")
    lines.append("| 排名 | 风格名称 | 工具 | 匹配度 | 难度 |")
    lines.append("|------|---------|------|--------|------|")
    for m in matches:
        tool_name = TOOL_NAMES.get(m.tool, m.tool)
        diff_name = DIFFICULTY_NAMES.get(m.difficulty, m.difficulty)
        lines.append(
            f"| #{m.rank} | {m.style_name} | {tool_name} | {m.match_score:.1%} | {diff_name} |"
        )
    lines.append("")

    # 最佳匹配详情
    if matches:
        best = matches[0]
        tool_name = TOOL_NAMES.get(best.tool, best.tool)
        lines.append(f"## ✅ 最佳匹配: {best.style_name}")
        lines.append(f"**工具**: {tool_name}")
        lines.append(f"**操作路径**: `{best.tool_path}`")
        lines.append(f"**匹配度**: {best.match_score:.1%}")
        lines.append(f"**难度**: {DIFFICULTY_NAMES.get(best.difficulty, best.difficulty)}")
        lines.append(f"**标签**: {' '.join(f'`{t}`' for t in best.tags)}")
        lines.append("")

        lines.append("### 📐 精确参数")
        params = best.params
        lines.append("```")
        lines.append(f"{'亮度':　<12} {params.get('brightness', 0):>+5}")
        lines.append(f"{'对比度':　<12} {params.get('contrast', 0):>+5}")
        lines.append(f"{'高光':　<12} {params.get('highlights', 0):>+5}")
        lines.append(f"{'阴影':　<12} {params.get('shadows', 0):>+5}")
        if params.get('whites', 0) != 0:
            lines.append(f"{'白色色阶':　<12} {params.get('whites', 0):>+5}")
        if params.get('blacks', 0) != 0:
            lines.append(f"{'黑色色阶':　<12} {params.get('blacks', 0):>+5}")
        lines.append(f"{'色温':　<12} {params.get('color_temp', 0):>+5}")
        lines.append(f"{'色调':　<12} {params.get('tint', 0):>+5}")
        lines.append(f"{'饱和度':　<12} {params.get('saturation', 0):>+5}")
        lines.append(f"{'自然饱和度':　<12} {params.get('vibrance', 0):>+5}")
        lines.append(f"{'纹理/磨皮':　<12} {params.get('texture', 0):>+5}")
        lines.append(f"{'清晰度':　<12} {params.get('clarity', 0):>+5}")
        if params.get('dehaze', 0) != 0:
            lines.append(f"{'去雾':　<12} {params.get('dehaze', 0):>+5}")
        if params.get('grain', 0) > 0:
            lines.append(f"{'颗粒':　<12} {params.get('grain', 0):>+5}")
        if params.get('fade', 0) > 0:
            lines.append(f"{'褪色':　<12} {params.get('fade', 0):>+5}")
        if params.get('vignette', 0) != 0:
            lines.append(f"{'暗角':　<12} {params.get('vignette', 0):>+5}")
        lines.append(f"{'锐化':　<12} {params.get('sharpness', 0):>+5}")
        if params.get('skin_smooth', 0) > 0:
            lines.append(f"{'美颜-磨皮':　<12} {params.get('skin_smooth', 0):>+5}")
        if params.get('skin_whiten', 0) > 0:
            lines.append(f"{'美颜-美白':　<12} {params.get('skin_whiten', 0):>+5}")
        lines.append("```")

        # 来源
        if best.source:
            lines.append(f"\n📎 *参考来源: {best.source}*")

    # 其他匹配方案
    if len(matches) > 1:
        lines.append("\n## 🔄 其他备选方案")
        for m in matches[1:]:
            tool_name = TOOL_NAMES.get(m.tool, m.tool)
            lines.append(f"\n### {m.style_name} ({m.match_score:.1%})")
            lines.append(f"- **工具**: {tool_name}")
            lines.append(f"- **路径**: `{m.tool_path}`")
            lines.append(f"- **难度**: {DIFFICULTY_NAMES.get(m.difficulty, m.difficulty)}")
            key_params = {}
            for k in ["brightness", "contrast", "color_temp", "saturation"]:
                if k in m.params:
                    key_params[k] = m.params[k]
            lines.append(f"- **核心参数**: {json.dumps(key_params, ensure_ascii=False)}")

    # 避坑提醒
    lines.append("\n---")
    lines.append("\n## ⚠️ 使用提醒")
    lines.append("- 参数为参考区间值，请根据你的原图光线微调 ±5~10")
    lines.append("- 不同版本APP的滤镜参数可能有细微差异")
    lines.append("- 人像修图建议保留皮肤纹理，避免过度磨皮")
    lines.append("- 修图仅用于个人娱乐，请勿用于伪造或侵权用途")

    return "\n".join(lines)


def generate_preset_json(match: MatchedPreset) -> dict:
    """生成标准化预设 JSON 文件（可直接导入到对应工具）"""
    return {
        "preset_name": match.style_name,
        "preset_name_en": match.style_name_en,
        "created_by": "滤镜反向工程 Skill",
        "created_at": datetime.now().isoformat(),
        "tool": match.tool,
        "tool_path": match.tool_path,
        "category": match.category,
        "difficulty": match.difficulty,
        "tags": match.tags,
        "match_score": match.match_score,
        "params": match.params,
        "source": match.source,
        "version": "1.0",
        "notes": "参数为参考值，实际使用时建议根据原图微调 ±5~10",
    }


def generate_lr_xmp(match: MatchedPreset) -> str:
    """生成 Lightroom 兼容的 .xmp 预设文件内容"""
    params = match.params

    # 参数映射 (我们的值 → LR xmp值)
    def to_xmp(key: str, lr_key: str) -> str:
        val = params.get(key, 0)
        scaled = val
        if key == "color_temp":
            scaled = val / 10.0
        elif key == "grain":
            scaled = val * 1.67
        elif key == "vignette":
            scaled = val * 2.0
        return f'   {lr_key}="{scaled:+d}"'

    crs_lines = []
    crs_lines.append(f'   crs:Exposure2012="{params.get("brightness", 0) / 20:+.2f}"')
    crs_lines.append(f'   crs:Contrast2012="{params.get("contrast", 0):+d}"')
    crs_lines.append(f'   crs:Highlights2012="{params.get("highlights", 0):+d}"')
    crs_lines.append(f'   crs:Shadows2012="{params.get("shadows", 0):+d}"')
    crs_lines.append(f'   crs:Whites2012="{params.get("whites", 0):+d}"')
    crs_lines.append(f'   crs:Blacks2012="{params.get("blacks", 0):+d}"')
    crs_lines.append(
        f'   crs:Temperature="{params.get("color_temp", 0) / 10:+.1f}"'
    )
    crs_lines.append(f'   crs:Tint="{params.get("tint", 0):+d}"')
    crs_lines.append(f'   crs:Saturation="{params.get("saturation", 0):+d}"')
    crs_lines.append(f'   crs:Vibrance="{params.get("vibrance", 0):+d}"')
    crs_lines.append(f'   crs:Texture="{params.get("texture", 0):+d}"')
    crs_lines.append(f'   crs:Clarity2012="{params.get("clarity", 0):+d}"')
    crs_lines.append(f'   crs:Dehaze="{params.get("dehaze", 0):+d}"')
    crs_lines.append(f'   crs:GrainAmount="{params.get("grain", 0):+d}"')
    crs_lines.append(f'   crs:PostCropVignetteAmount="{params.get("vignette", 0):+d}"')

    xmp = f"""<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Adobe XMP Core">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
   xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
   crs:PresetName="{match.style_name}"
{chr(10).join(crs_lines)}
   crs:ProcessVersion="15.0"/>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""

    return xmp
