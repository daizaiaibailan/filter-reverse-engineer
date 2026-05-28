"""
FastAPI 应用入口 - 滤镜反向工程 Skill

启动:
    uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

API 端点:
    POST /api/analyze         - 上传图片，分析+匹配
    GET  /api/presets         - 预设列表
    GET  /api/presets/{id}    - 预设详情
    GET  /api/download/{id}   - 下载预设文件 (.json)
    GET  /api/download/{id}/xmp - 下载 LR 预设文件 (.xmp)
    GET  /api/stats           - 向量库统计
    GET  /api/health          - 健康检查
"""
import os
import shutil
import json
import logging
import uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, Query, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.models import (
    AnalyzeResponse,
    ImageDiagnosis,
    ImageFeatures,
    PresetListResponse,
    PresetSummary,
    PresetDetailResponse,
    PresetDownloadResponse,
)
from backend.multimodal import analyze_image
from backend.cv_features import extract_feature_vector, extract_all
from backend.matcher import (
    match_all,
    get_preset_detail,
    list_presets,
    get_collection_stats,
)
from backend.generator import (
    generate_markdown_report,
    generate_preset_json,
    generate_lr_xmp,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(settings.UPLOAD_DIR)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".heic", ".heif"}


def validate_image(filename: str) -> bool:
    ext = Path(filename).suffix.lower()
    return ext in ALLOWED_EXTENSIONS


# ── 健康检查 ──

@app.get("/api/health")
def health():
    return {"status": "ok", "version": settings.VERSION}


# ── 核心接口: 图片上传 + 分析 + 匹配 ──

@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(
    image: UploadFile = File(...),
    tool_filter: str = Form(None),
    style_preference: str = Form(None),
    top_k: int = Form(3),
    format: str = Form("json"),
):
    """
    上传一张图片，返回滤镜反向工程结果。

    - **image**: 图片文件 (JPG/PNG/WebP)
    - **tool_filter**: 可选，限定工具 (xingtu/meitu/lightroom)
    - **style_preference**: 可选，风格偏好 (natural/korean/japanese/vintage/film/cyberpunk)
    - **top_k**: 返回 Top-K 结果 (1~5)
    - **format**: 输出格式 (json/markdown)，markdown 格式返回纯文本
    """

    if not image.filename:
        raise HTTPException(400, "请上传图片文件")

    if not validate_image(image.filename):
        raise HTTPException(
            400,
            f"不支持的图片格式。支持: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # 保存上传图片
    ext = Path(image.filename).suffix.lower()
    save_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / save_name

    try:
        with open(save_path, "wb") as f:
            shutil.copyfileobj(image.file, f)
    except Exception as e:
        raise HTTPException(500, f"图片保存失败: {e}")

    try:
        # 1. 多模态识别
        logger.info(f"分析图片: {save_name}")
        raw_diagnosis = analyze_image(str(save_path))
        logger.info(f"豆包返回: {json.dumps(raw_diagnosis, ensure_ascii=False)[:300]}")

        feats_raw = raw_diagnosis.get("features", {})
        features = ImageFeatures(**feats_raw)
        diagnosis = ImageDiagnosis(
            features=features,
            description=raw_diagnosis.get("description", ""),
            problems=raw_diagnosis.get("problems", []),
            suggested_style=raw_diagnosis.get("suggested_style", ""),
        )

        # 2. CV 提取真实特征向量（替代LLM猜的0）
        cv_params = extract_all(str(save_path))
        feature_vector = extract_feature_vector(str(save_path))
        logger.info(f"CV特征: {json.dumps({k:round(v,1) for k,v in cv_params.items() if v!=0}, ensure_ascii=False)}")

        # 用CV数值覆盖LLM返回的0值
        for k, v in cv_params.items():
            if feats_raw.get(k, 0) == 0 and v != 0:
                feats_raw[k] = v

        # 3. 向量匹配
        matches = match_all(
            feature_vector=feature_vector,
            diagnosis=raw_diagnosis,
            tool_filter=tool_filter,
            style_preference=style_preference,
            top_k=top_k,
        )

        # 如果 format=markdown，返回纯文本
        if format == "markdown":
            md = generate_markdown_report(diagnosis, matches)
            return PlainTextResponse(content=md, media_type="text/plain; charset=utf-8")

        return AnalyzeResponse(
            success=True,
            message=f"匹配到 {len(matches)} 个相似预设",
            diagnosis=diagnosis,
            matches=matches,
            tool_used=settings.VISION_PROVIDER,
        )

    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(500, str(e))
    except Exception as e:
        logger.exception("分析过程异常")
        raise HTTPException(500, f"分析失败: {str(e)}")
    finally:
        # 定期清理上传文件（保留最近100个）
        pass


# ── 预设列表 ──

@app.get("/api/presets", response_model=PresetListResponse)
def list_preset(
    tool: str = Query(None, description="工具筛选: xingtu/meitu/lightroom"),
    category: str = Query(None, description="分类筛选: portrait/food/landscape..."),
    difficulty: str = Query(None, description="难度筛选: beginner/intermediate/advanced"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """获取预设列表（支持筛选和分页）"""
    total, presets = list_presets(
        tool_filter=tool,
        category_filter=category,
        difficulty_filter=difficulty,
        limit=limit,
        offset=offset,
    )
    return PresetListResponse(
        total=total,
        presets=[PresetSummary(**p) for p in presets],
    )


# ── 预设详情 ──

@app.get("/api/presets/{preset_id}", response_model=PresetDetailResponse)
def get_preset(preset_id: str):
    """获取单条预设的完整参数"""
    detail = get_preset_detail(preset_id)
    if not detail:
        raise HTTPException(404, f"预设不存在: {preset_id}")

    vec = []

    return PresetDetailResponse(
        preset_id=detail["preset_id"],
        style_name=detail["style_name"],
        style_name_en=detail["style_name_en"],
        tool=detail["tool"],
        tool_path=detail["tool_path"],
        category=detail["category"],
        difficulty=detail["difficulty"],
        tags=detail["tags"],
        params=detail["params"],
        match_vector=vec,
        source=detail["source"],
    )


# ── 下载预设文件 ──

@app.get("/api/download/{preset_id}")
def download_preset(preset_id: str):
    """下载 JSON 格式预设文件（可导入到对应修图工具）"""
    detail = get_preset_detail(preset_id)
    if not detail:
        raise HTTPException(404, f"预设不存在: {preset_id}")

    from backend.models import MatchedPreset
    match = MatchedPreset(
        rank=1,
        preset_id=detail["preset_id"],
        style_name=detail["style_name"],
        style_name_en=detail["style_name_en"],
        tool=detail["tool"],
        tool_path=detail["tool_path"],
        category=detail["category"],
        difficulty=detail["difficulty"],
        tags=detail["tags"],
        params=detail["params"],
        match_score=1.0,
        source=detail["source"],
    )
    preset_json = generate_preset_json(match)

    safe_name = detail["style_name"].replace("/", "_").replace(" ", "_")
    filename = f"{detail['tool']}_{safe_name}_preset.json"

    filepath = UPLOAD_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(preset_json, f, ensure_ascii=False, indent=2)

    return FileResponse(
        path=str(filepath),
        media_type="application/json",
        filename=filename,
    )


@app.get("/api/download/{preset_id}/xmp")
def download_preset_xmp(preset_id: str):
    """下载 Lightroom .xmp 格式预设文件"""
    detail = get_preset_detail(preset_id)
    if not detail:
        raise HTTPException(404, f"预设不存在: {preset_id}")

    from backend.models import MatchedPreset
    match = MatchedPreset(
        rank=1,
        preset_id=detail["preset_id"],
        style_name=detail["style_name"],
        style_name_en=detail["style_name_en"],
        tool=detail["tool"],
        tool_path=detail["tool_path"],
        category=detail["category"],
        difficulty=detail["difficulty"],
        tags=detail["tags"],
        params=detail["params"],
        match_score=1.0,
        source=detail["source"],
    )
    xmp_content = generate_lr_xmp(match)

    safe_name = detail["style_name"].replace("/", "_").replace(" ", "_")
    filename = f"{safe_name}.xmp"

    filepath = UPLOAD_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(xmp_content)

    return FileResponse(
        path=str(filepath),
        media_type="application/xml",
        filename=filename,
    )


# ── 统计 ──

@app.get("/api/stats")
def stats():
    """获取向量库统计"""
    stats = get_collection_stats()
    stats["version"] = settings.VERSION
    stats["vision_provider"] = settings.VISION_PROVIDER
    return stats


# ── 静态文件 (前端) ──

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
frontend_dir.mkdir(exist_ok=True)

if (frontend_dir / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.HOST, port=settings.PORT, log_level="info")
