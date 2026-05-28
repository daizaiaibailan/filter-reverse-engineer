"""
CV 特征提取模块 - 用传统计算机视觉算法从图片中计算真实的调色参数

替代多模态LLM的"猜0"行为，提供基于像素的客观数值提取
"""
import cv2
import numpy as np


def _load_image(path: str) -> np.ndarray:
    """加载图片，BGR格式"""
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"无法读取图片: {path}")
    return img


def _to_float(img: np.ndarray) -> np.ndarray:
    return img.astype(np.float32) / 255.0


# ── 亮度相关 ──

def extract_brightness(img: np.ndarray) -> float:
    """
    整体亮度: V通道均值 → 映射到 [-100, 100]
    0.5 = 正常, <0.3 = 偏暗, >0.7 = 偏亮
    """
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    v_mean = np.mean(hsv[:, :, 2]) / 255.0
    # V均值 0.5 映射到 0,  0.3 → -40, 0.7 → +40
    return round((v_mean - 0.5) * 200, 0)


def extract_contrast(img: np.ndarray) -> float:
    """
    对比度: V通道标准差 → 映射到 [-100, 100]
    0.08 = 正常, <0.04 = 低对比, >0.15 = 高对比
    """
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    v_std = np.std(hsv[:, :, 2]) / 255.0
    # std 0.08 映射到 0,  0.04 → -25, 0.15 → +35
    return round((v_std - 0.08) * 700, 0)


def _v_channel(img: np.ndarray) -> np.ndarray:
    """获取归一化V通道（0~1）"""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return hsv[:, :, 2].astype(np.float32) / 255.0


def extract_highlights(img: np.ndarray) -> float:
    """高光: V通道95%分位 → 映射 [-100, 100]"""
    v = _v_channel(img).flatten()
    p95 = np.percentile(v, 95)
    return round((p95 - 0.75) * 400, 0)


def extract_shadows(img: np.ndarray) -> float:
    """阴影: V通道5%分位 → 映射 [-100, 100]"""
    v = _v_channel(img).flatten()
    p05 = np.percentile(v, 5)
    return round((p05 - 0.15) * 400, 0)


def extract_whites(img: np.ndarray) -> float:
    """白色色阶: V通道99%分位 → [-100, 100]"""
    v = _v_channel(img).flatten()
    p99 = np.percentile(v, 99)
    return round((p99 - 0.9) * 600, 0)


def extract_blacks(img: np.ndarray) -> float:
    """黑色色阶: V通道1%分位 → [-100, 100]"""
    v = _v_channel(img).flatten()
    p01 = np.percentile(v, 1)
    return round((p01 - 0.05) * 600, 0)


# ── 色彩相关 ──

def extract_color_temp(img: np.ndarray) -> float:
    """
    色温: R/B 通道比值 → 映射 [-100, 100]
    R/B > 1.1 = 偏暖,  R/B < 0.9 = 偏冷
    """
    f = _to_float(img)
    r_mean = np.mean(f[:, :, 2])
    b_mean = np.mean(f[:, :, 0])
    ratio = r_mean / (b_mean + 1e-10)
    return round((ratio - 1.0) * 400, 0)


def extract_tint(img: np.ndarray) -> float:
    """色调: G/(R+B) → [-100, 100], 偏绿→负, 偏洋红→正"""
    f = _to_float(img)
    g_mean = np.mean(f[:, :, 1])
    rb_mean = (np.mean(f[:, :, 2]) + np.mean(f[:, :, 0])) / 2.0
    ratio = g_mean / (rb_mean + 1e-10)
    return round((ratio - 1.0) * 500, 0)


def extract_saturation(img: np.ndarray) -> float:
    """
    饱和度: HSV S通道均值 → [-100, 100]
    0.3 = 正常, <0.1 = 低饱和, >0.6 = 高饱和
    """
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    s_mean = np.mean(hsv[:, :, 1]) / 255.0
    return round((s_mean - 0.3) * 250, 0)


def extract_vibrance(img: np.ndarray) -> float:
    """
    自然饱和度: 加权饱和度 (低饱和度区域加权更高 → vibrance效果)
    类似: vibrance = 均值 * 0.7 + 低饱和区域 * 0.3
    """
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    s = hsv[:, :, 1].astype(np.float32) / 255.0
    # 对低饱和度像素给更高权重
    weights = 1.0 / (s + 0.1)
    weighted = np.average(s, weights=weights)
    return round((weighted - 0.25) * 280, 0)


# ── 纹理/质感 ──

def extract_texture(img: np.ndarray) -> float:
    """
    纹理(磨皮程度): 高频分量 → [-100, 100]
    Laplacian方差越大 → 纹理越多(正), 越光滑 → 负值
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    lap_var = lap.var()
    # lap_var 1000 → 0, 500 → -10(磨皮), 3000 → +20(多纹理)
    return round(((lap_var - 1000) / 100) * -1, 0)


def extract_clarity(img: np.ndarray) -> float:
    """
    清晰度: 局部对比度（微对比）
    用边缘梯度均值来衡量
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    mag = np.sqrt(gx**2 + gy**2)
    mean_mag = np.mean(mag)
    # 15 → 0, 30 → +15, 5 → -10
    return round((mean_mag - 15) * 1.0, 0)


def extract_dehaze(img: np.ndarray) -> float:
    """
    去雾程度: 暗通道先验 → [-100, 100]
    暗通道越亮 → 雾越多 → 需要去雾(正)
    """
    f = _to_float(img)
    dark = np.min(f, axis=2)
    dark_mean = np.mean(dark)
    # dark_mean 0.3 → 0, 0.6 → +30(有雾), 0.1 → -20(清晰)
    return round((dark_mean - 0.3) * 150, 0)


def extract_grain(img: np.ndarray) -> float:
    """
    颗粒/噪点: 平坦区域噪声标准差 → [0, 100]
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # 取平坦区域 (梯度小的区域)
    lap = cv2.Laplacian(gray.astype(np.uint8), cv2.CV_64F).astype(np.float32)
    flat_mask = (np.abs(lap) < 5).astype(np.float32)

    if flat_mask.sum() < 100:
        return 0.0

    noise_std = np.sqrt(
        np.average((gray - np.mean(gray)) ** 2, weights=flat_mask)
    )
    # noise_std 3 → 0, 10 → 20, 20 → 50
    return round(max(0, (noise_std - 3) * 3), 0)


def extract_fade(img: np.ndarray) -> float:
    """
    褪色程度: 黑场亮度 → [0, 100]
    最暗区域越亮 → 褪色越多
    """
    v = _v_channel(img).flatten()
    p05 = np.percentile(v, 5)
    return round(max(0, (p05 - 0.03) * 400), 0)


def extract_vignette(img: np.ndarray) -> float:
    """暗角: 四角 vs 中心亮度比 → [-100, 100]"""
    v = _v_channel(img)
    h, w = v.shape
    m = min(h, w) // 8
    # 中心区域
    center = v[h//3:2*h//3, w//3:2*w//3].mean()
    # 四角
    corners = np.concatenate([
        v[:m, :m].flatten(),
        v[:m, -m:].flatten(),
        v[-m:, :m].flatten(),
        v[-m:, -m:].flatten(),
    ]).mean()
    ratio = corners / (center + 1e-10)
    # ratio 0.8 →  0(无暗角), ratio 0.4 → -40(重暗角)
    return round((ratio - 1.0) * 200, 0)


def extract_sharpness(img: np.ndarray) -> float:
    """锐化: Laplacian方差 → [-100, 100]"""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    return round(((lap_var - 800) / 80), 0)


# ── 不可计算项 ──

def extract_skin_smooth(img: np.ndarray) -> float:
    """美颜磨皮: 无法从单图计算，返回 0"""
    return 0.0


def extract_skin_whiten(img: np.ndarray) -> float:
    """美颜美白: 无法从单图计算，返回 0"""
    return 0.0


# ── 统一接口 ──

EXTRACTORS = [
    ("brightness",  extract_brightness),
    ("contrast",    extract_contrast),
    ("highlights",  extract_highlights),
    ("shadows",     extract_shadows),
    ("whites",      extract_whites),
    ("blacks",      extract_blacks),
    ("color_temp",  extract_color_temp),
    ("tint",        extract_tint),
    ("saturation",  extract_saturation),
    ("vibrance",    extract_vibrance),
    ("texture",     extract_texture),
    ("clarity",     extract_clarity),
    ("dehaze",      extract_dehaze),
    ("grain",       extract_grain),
    ("fade",        extract_fade),
    ("vignette",    extract_vignette),
    ("sharpness",   extract_sharpness),
    ("skin_smooth", extract_skin_smooth),
    ("skin_whiten", extract_skin_whiten),
]


def extract_all(image_path: str) -> dict:
    """
    从图片中提取所有19维调色参数

    Returns:
        {"brightness": 12.0, "contrast": -5.0, ...}
    """
    img = _load_image(image_path)
    result = {}
    for name, fn in EXTRACTORS:
        try:
            val = fn(img)
            # 裁剪到 [-100, 100] / [0, 100]
            if name in ("grain", "fade"):
                result[name] = max(0.0, min(100.0, float(val)))
            else:
                result[name] = max(-100.0, min(100.0, float(val)))
        except Exception as e:
            result[name] = 0.0
    return result


def extract_feature_vector(image_path: str) -> list[float]:
    """提取19维特征向量（用于FAISS匹配）"""
    params = extract_all(image_path)
    keys = [
        "brightness", "contrast", "highlights", "shadows",
        "whites", "blacks", "color_temp", "tint",
        "saturation", "vibrance", "texture", "clarity",
        "dehaze", "grain", "fade", "vignette", "sharpness",
        "skin_smooth", "skin_whiten",
    ]
    return [float(params.get(k, 0.0)) for k in keys]
