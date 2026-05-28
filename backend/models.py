"""
Pydantic 数据模型 - 请求/响应结构定义
"""
from pydantic import BaseModel, Field
from typing import Optional


# ── 请求体 ──

class AnalyzeRequest(BaseModel):
    """用户上传图片分析请求"""
    tool_filter: Optional[str] = Field(
        default=None,
        description="指定工具筛选: xingtu / meitu / lightroom / vsco",
        pattern=r"^(xingtu|meitu|lightroom|vsco)?$",
    )
    style_preference: Optional[str] = Field(
        default=None,
        description="风格偏好: natural / korean / japanese / vintage / film / cyberpunk",
    )
    top_k: int = Field(default=3, ge=1, le=5, description="返回Top-K条结果")


# ── 多模态识别结果 ──

class ImageFeatures(BaseModel):
    """多模态模型提取的图片特征"""
    brightness: float = Field(description="整体亮度", ge=-100, le=100)
    contrast: float = Field(description="对比度", ge=-100, le=100)
    highlights: float = Field(description="高光", ge=-100, le=100)
    shadows: float = Field(description="阴影", ge=-100, le=100)
    whites: float = Field(description="白色色阶", ge=-100, le=100)
    blacks: float = Field(description="黑色色阶", ge=-100, le=100)
    color_temp: float = Field(description="色温 (负=冷/蓝, 正=暖/黄)", ge=-100, le=100)
    tint: float = Field(description="色调 (负=绿, 正=洋红)", ge=-100, le=100)
    saturation: float = Field(description="饱和度", ge=-100, le=100)
    vibrance: float = Field(description="自然饱和度", ge=-100, le=100)
    texture: float = Field(description="纹理/磨皮程度", ge=-100, le=100)
    clarity: float = Field(description="清晰度", ge=-100, le=100)
    dehaze: float = Field(description="去雾", ge=-100, le=100)
    grain: float = Field(description="颗粒感", ge=0, le=100)
    fade: float = Field(description="褪色程度", ge=0, le=100)
    vignette: float = Field(description="暗角", ge=-100, le=100)
    sharpness: float = Field(description="锐化程度", ge=-100, le=100)

    image_type: str = Field(description="图片类型: portrait/food/landscape/night_city/street/other")
    dominant_colors: list[str] = Field(description="主色调: 如 ['暖黄','白','淡粉']")
    style_tags: list[str] = Field(description="风格标签: 如 ['ins风','低饱和','复古']")


class ImageDiagnosis(BaseModel):
    """完整图片诊断"""
    features: ImageFeatures
    description: str = Field(description="图片一句话描述")
    problems: list[str] = Field(description="识别到的问题: 如 ['偏暗','偏黄']")
    suggested_style: str = Field(description="推荐风格: 清透奶油肌 / 复古胶片 / 高级质感...")


# ── 匹配结果 ──

class MatchedPreset(BaseModel):
    """单条匹配结果"""
    rank: int = Field(description="排名 1/2/3")
    preset_id: str
    style_name: str
    style_name_en: str
    tool: str
    tool_path: str
    category: str
    difficulty: str
    tags: list[str]
    params: dict
    match_score: float = Field(description="匹配度 0.0~1.0", ge=0, le=1)
    source: str = ""


class AnalyzeResponse(BaseModel):
    """完整分析响应"""
    success: bool = True
    message: str = ""
    diagnosis: Optional[ImageDiagnosis] = None
    matches: list[MatchedPreset] = []
    tool_used: str = ""


# ── 预设列表 ──

class PresetSummary(BaseModel):
    """预设摘要（列表用）"""
    preset_id: str
    style_name: str
    style_name_en: str
    tool: str
    category: str
    difficulty: str
    tags: list[str]
    source: str


class PresetListResponse(BaseModel):
    total: int
    presets: list[PresetSummary]


class PresetDetailResponse(BaseModel):
    """单条预设详情"""
    preset_id: str
    style_name: str
    style_name_en: str
    tool: str
    tool_path: str
    category: str
    difficulty: str
    tags: list[str]
    params: dict
    match_vector: list[float]
    source: str


# ── 预设下载 ──

class PresetDownloadResponse(BaseModel):
    """预设文件下载信息"""
    filename: str
    content_type: str = "application/json"
    tool: str
    preset_name: str
    params: dict
