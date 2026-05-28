"""批量生成高质量滤镜预设 - 基于已知风格参数规则"""
import json
import os
import hashlib
import random

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(BASE, "data", "presets.jsonl")
BACKUP = OUTPUT + ".backup"

random.seed(123)

# ── 参数生成规则 ──

def base_params(p):
    """补全默认值"""
    defaults = {"brightness":0,"contrast":0,"highlights":0,"shadows":0,"whites":0,"blacks":0,
                "color_temp":0,"tint":0,"saturation":0,"vibrance":0,"texture":0,"clarity":0,
                "dehaze":0,"grain":0,"fade":0,"vignette":0,"sharpness":0,
                "skin_smooth":0,"skin_whiten":0}
    for k,v in defaults.items():
        p.setdefault(k,v)
    return p

def j(params, amount=3):
    """微调参数，增加自然变化"""
    r = {}
    for k,v in params.items():
        if v == 0:
            r[k] = random.choice([0, random.randint(-amount, amount)])
        else:
            r[k] = v + random.randint(-amount, amount)
    return r

def mk_id(name):
    return "g_" + hashlib.md5(name.encode()).hexdigest()[:10]

def mk_vec(p):
    keys = ["brightness","contrast","highlights","shadows","whites","blacks",
            "color_temp","tint","saturation","vibrance","texture","clarity",
            "dehaze","grain","fade","vignette","sharpness","skin_smooth","skin_whiten"]
    return [p.get(k,0) for k in keys]

# ── 人像风格模板 ──
PORTRAIT_STYLES = []

# 清透系列 (醒图)
for i, (name, b, c, ct) in enumerate([
    ("清透奶油肌",    15, -5, -8),
    ("清透水光肌",    12, -8, -10),
    ("清透婴儿肌",    18, -8, -5),
    ("清透裸感",      10, -3, -5),
    ("清透初恋感",    15, -8, -5),
    ("清透氧气感",    13, -6, -8),
]):
    for tool in ["xingtu", "meitu"]:
        for _ in range(2):
            p = base_params({"brightness":b, "contrast":c, "highlights":-10, "shadows":15, "color_temp":ct,
                             "tint":3, "saturation":-5, "vibrance":10, "texture":-14, "clarity":6,
                             "grain":2, "fade":3, "sharpness":10, "skin_smooth":22, "skin_whiten":18})
            p = j(p, 3)
            full_name = f"{tool}_{name}" + (f"_v{_+1}" if _ > 0 else "")
            PORTRAIT_STYLES.append({
                "id": mk_id(full_name), "style_name": name, "style_name_en": name,
                "tool": tool, "tool_path": f"人像→美颜→{name}",
                "category": "portrait", "tags": ["人像","清透","显白","日常","一键美颜"],
                "difficulty": "beginner", "params": p, "match_vector": mk_vec(p),
                "source": "参数规则生成"
            })

# 韩系系列
for i, (name, b, ct, ss) in enumerate([
    ("韩系水光肌",    12, -12, 22),
    ("韩系玻璃肌",    10, -14, 18),
    ("韩系雾面感",    8, -8, 15),
    ("韩系透亮妆",    14, -10, 20),
    ("韩系女团风",    10, -14, 18),
]):
    for tool in ["xingtu"]:
        p = base_params({"brightness":b, "contrast":-6, "highlights":8, "shadows":12, "color_temp":ct,
                         "tint":5, "saturation":-8, "vibrance":12, "texture":-10, "clarity":-3,
                         "dehaze":-3, "grain":0, "fade":2, "sharpness":5, "skin_smooth":ss, "skin_whiten":22})
        p = j(p, 3)
        full_name = f"xingtu_{name}"
        PORTRAIT_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"人像→风格→{name}",
            "category": "portrait", "tags": ["人像","韩系","水光","韩妆","通透"],
            "difficulty": "intermediate", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# ins冷白/高级感系列
for i, (name, b, ct, sat) in enumerate([
    ("ins冷白皮",     10, -22, -18),
    ("高级灰调",      3, -5, -30),
    ("北欧清冷",      5, -15, -35),
    ("冷淡风",        2, -18, -32),
]):
    for tool in ["xingtu", "meitu"]:
        p = base_params({"brightness":b, "contrast":8, "highlights":-10, "shadows":5, "color_temp":ct,
                         "tint":3, "saturation":sat, "vibrance":-10, "texture":3, "clarity":10,
                         "dehaze":5, "grain":5, "fade":5, "sharpness":12, "skin_smooth":10, "skin_whiten":20})
        p = j(p, 3)
        full_name = f"{tool}_{name}"
        PORTRAIT_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"人像→风格→{name}",
            "category": "portrait", "tags": ["人像","冷白","ins风","高级感","冷调"],
            "difficulty": "intermediate", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# 日系系列
for name, b, ct in [("日系清新", 20, -5), ("日杂胶片", 5, -3), ("日系透明感", 22, -3), ("日系文艺", 12, -5)]:
    for tool in ["xingtu", "meitu"]:
        p = base_params({"brightness":b, "contrast":-8, "highlights":8, "shadows":12, "color_temp":ct,
                         "tint":-3, "saturation":-8, "vibrance":8, "texture":-8, "clarity":-8,
                         "dehaze":-3, "grain":6, "fade":8, "sharpness":-3, "skin_smooth":12, "skin_whiten":12})
        p = j(p, 3)
        full_name = f"{tool}_{name}"
        PORTRAIT_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"人像→日系→{name}",
            "category": "portrait", "tags": ["人像","日系","清新","少女","文艺"],
            "difficulty": "beginner", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# 复古/港风系列
for name, ct, sat in [("复古胶片", 10, -8), ("港风复古", 12, 10), ("美式暖调", 15, -3), ("法式浪漫", 8, -5)]:
    for tool in ["xingtu", "lightroom"]:
        p = base_params({"brightness":-5, "contrast":14, "highlights":-15, "shadows":-8, "color_temp":ct,
                         "tint":-5, "saturation":sat, "vibrance":-3, "texture":3, "clarity":3,
                         "grain":20, "fade":10, "vignette":18, "sharpness":-3, "skin_smooth":3, "skin_whiten":0})
        p = j(p, 3)
        full_name = f"{tool}_{name}"
        PORTRAIT_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"滤镜→复古→{name}",
            "category": "portrait", "tags": ["人像","复古","胶片","港风","文艺"],
            "difficulty": "intermediate", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# ── 风景风格模板 ──
LANDSCAPE_STYLES = []

for name, b, ct, sat, vib in [
    ("青橙调色",   -3, -8,  0, 15),
    ("电影青调",   -5, -12, -10, 8),
    ("日系蓝调",   8, -15, -10, 10),
    ("日系绿调",   12, -5, -5, 15),
    ("暖阳金调",   5, 15, 5, 12),
    ("暗调情绪",   -12, 5, -20, -10),
    ("宫崎骏风",   12, -8, 10, 20),
    ("油画质感",   5, 8, 15, 20),
    ("水墨江南",   -5, 0, -80, -70),
    ("雾霾蓝调",   -5, -25, -20, -10),
    ("橘子海",     5, 18, 10, 18),
    ("冰雪世界",   12, -20, -18, -8),
    ("秋日氛围",   5, 12, 8, 15),
    ("沙漠棕调",   3, 18, -3, 8),
    ("草木绿",     5, -3, 8, 12),
]:
    for tool in ["lightroom", "xingtu"]:
        p = base_params({"brightness":b, "contrast":8, "highlights":-10, "shadows":5, "color_temp":ct,
                         "tint":random.choice([-5,0,5]), "saturation":sat, "vibrance":vib,
                         "texture":8, "clarity":12, "dehaze":8, "grain":5, "fade":3, "vignette":10,
                         "sharpness":12, "skin_smooth":0, "skin_whiten":0})
        p = j(p, 3)
        full_name = f"{tool}_{name}"
        LANDSCAPE_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"滤镜→风景→{name}",
            "category": "landscape", "tags": ["风景","旅行","调色",name[:2]],
            "difficulty": "intermediate", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# ── 美食风格 ──
FOOD_STYLES = []
for name, b, ct, sat in [
    ("美食暖调", 10, 20, 15), ("暗调美食", -15, 5, -10), ("日系美食", 12, -3, -5),
    ("咖啡棕调", -5, 15, -10), ("烘焙日记", 8, 12, 5), ("深夜食堂", -8, 12, 8),
    ("下午茶时光", 10, 8, 3), ("港式茶记", -3, 12, 8),
]:
    for tool in ["xingtu", "meitu"]:
        p = base_params({"brightness":b, "contrast":5, "highlights":-8, "shadows":8, "color_temp":ct,
                         "tint":3, "saturation":sat, "vibrance":12, "texture":5, "clarity":8,
                         "grain":3, "fade":2, "vignette":8, "sharpness":8, "skin_smooth":0, "skin_whiten":0})
        p = j(p, 2)
        full_name = f"{tool}_{name}"
        FOOD_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"滤镜→美食→{name}",
            "category": "food", "tags": ["美食","调色",name[:2]],
            "difficulty": "beginner", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# ── 夜景/城市 ──
NIGHT_STYLES = []
for name, b, ct, sat in [
    ("赛博霓虹", -10, -20, 20), ("黑金色调", -10, 10, -80), ("蓝调时刻", -5, -18, -10),
    ("雨夜城市", -8, -10, 8), ("烟花夜景", -5, 5, 8),
]:
    for tool in ["lightroom", "xingtu"]:
        p = base_params({"brightness":b, "contrast":18, "highlights":-10, "shadows":-15, "color_temp":ct,
                         "tint":random.choice([-5,0,5,10]), "saturation":sat, "vibrance":15,
                         "texture":8, "clarity":20, "dehaze":12, "grain":8, "fade":2, "vignette":15,
                         "sharpness":18, "skin_smooth":0, "skin_whiten":0})
        p = j(p, 3)
        full_name = f"{tool}_{name}"
        NIGHT_STYLES.append({
            "id": mk_id(full_name), "style_name": name, "style_name_en": name,
            "tool": tool, "tool_path": f"滤镜→夜景→{name}",
            "category": "night_city", "tags": ["夜景","城市","霓虹","氛围"],
            "difficulty": "advanced", "params": p, "match_vector": mk_vec(p),
            "source": "参数规则生成"
        })

# ── VSCO 精确模拟 ──
VSCO_STYLES = []
vsco_data = [
    ("VSCO A6", "Analog", "vsco", 5, 10, 8, -5, 10),
    ("VSCO A8", "Analog Cool", "vsco", 3, 12, -8, -8, 8),
    ("VSCO C1", "Chromatic", "vsco", 3, 15, 5, 12, 8),
    ("VSCO C7", "Chromatic Warm", "vsco", 5, 18, 12, 15, 10),
    ("VSCO F2", "Mellow", "vsco", 8, -12, -3, -8, 5),
    ("VSCO G3", "Portrait", "vsco", 5, -3, 3, -3, 5),
    ("VSCO HB1", "Hypebeast", "vsco", -5, 18, -10, -15, 12),
    ("VSCO HB2", "Hypebeast II", "vsco", -8, 20, -5, -18, 15),
    ("VSCO KK1", "Krochet Kids", "vsco", 3, -3, 10, -8, 12),
    ("VSCO M5", "Moody", "vsco", -8, 15, 5, -20, 15),
    ("VSCO M6", "Moody Warm", "vsco", -5, 12, 12, -15, 12),
    ("VSCO P5", "Instant", "vsco", -3, 8, 12, -8, 15),
    ("VSCO S2", "Clean", "vsco", 12, -5, -3, -3, 3),
    ("VSCO S3", "Bright", "vsco", 15, -8, -5, 5, 3),
    ("VSCO T1", "Moody Fade", "vsco", -5, 8, 3, -12, 12),
]

for name, en, tool, b, c, ct, sat, grain in vsco_data:
    p = base_params({"brightness":b, "contrast":c, "highlights":-5, "shadows":3, "color_temp":ct,
                     "tint":random.choice([-3,0,3]), "saturation":sat, "vibrance":3,
                     "texture":0, "clarity":3, "grain":grain, "fade":5, "vignette":10,
                     "sharpness":3, "skin_smooth":5, "skin_whiten":0})
    p = j(p, 2)
    full_name = f"vsco_{name}"
    VSCO_STYLES.append({
        "id": mk_id(full_name), "style_name": f"{name} 模拟", "style_name_en": f"{name} {en}",
        "tool": tool, "tool_path": f"VSCO→{name}",
        "category": "portrait", "tags": ["VSCO","胶片","模拟",name],
        "difficulty": "beginner", "params": p, "match_vector": mk_vec(p),
        "source": "VSCO参考参数"
    })

# ── 合并去重 ──
all_presets = []
all_presets.extend(PORTRAIT_STYLES)
all_presets.extend(LANDSCAPE_STYLES)
all_presets.extend(FOOD_STYLES)
all_presets.extend(NIGHT_STYLES)
all_presets.extend(VSCO_STYLES)

seen = set()
deduped = []
for p in all_presets:
    name = p["style_name"] + "_" + p["tool"]
    if name not in seen:
        seen.add(name)
        deduped.append(p)

# 统计
tools = {}
cats = {}
for p in deduped:
    tools[p["tool"]] = tools.get(p["tool"], 0) + 1
    cats[p["category"]] = cats.get(p["category"], 0) + 1

print(f"  人像: {len(PORTRAIT_STYLES)}")
print(f"  风景: {len(LANDSCAPE_STYLES)}")
print(f"  美食: {len(FOOD_STYLES)}")
print(f"  夜景: {len(NIGHT_STYLES)}")
print(f"  VSCO: {len(VSCO_STYLES)}")
print(f"  总量: {len(deduped)} (去重后)")
print(f"  工具: {json.dumps(tools, ensure_ascii=False)}")
print(f"  分类: {json.dumps(cats, ensure_ascii=False)}")

# 备份 + 写入
if os.path.exists(OUTPUT) and not os.path.exists(BACKUP):
    import shutil
    shutil.copy(OUTPUT, BACKUP)

with open(OUTPUT, "w", encoding="utf-8") as f:
    for p in deduped:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")

print(f"\n  已写入: {OUTPUT}")
print(f"  运行: python scripts/import_presets.py --reset")
