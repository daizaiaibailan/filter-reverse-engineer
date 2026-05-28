# 预设数据采集指南

## 一、数据格式说明

`presets.jsonl` 中每条记录是一个 JSON 对象，包含以下字段：

### 必填字段
| 字段 | 类型 | 说明 | 示例 |
|------|------|------|------|
| id | string | 唯一标识 | `preset_001` |
| style_name | string | 风格中文名 | `清透奶油肌` |
| style_name_en | string | 风格英文名 | `Clear Cream Skin` |
| tool | string | 修图工具 | `xingtu` / `meitu` / `lightroom` / `vsco` |
| tool_path | string | 工具内操作路径 | `人像 → 自动美化 → 清透 → 奶油肌` |
| category | string | 分类 | `portrait` / `food` / `landscape` / `night_city` / `street` |
| tags | array | 搜索标签 | `["人像","自拍","显白"]` |
| difficulty | string | 难度 | `beginner` / `intermediate` / `advanced` |
| params | object | 参数键值对 | 见下方参数表 |
| match_vector | array | 标准化匹配向量 | 19维浮点数数组 |
| source | string | 数据来源 | `小红书` / `LR预设文件` / `用户贡献` |

### 参数键（params 字段）
```
brightness   : -100~100  亮度
contrast     : -100~100  对比度
highlights   : -100~100  高光
shadows      : -100~100  阴影
whites       : -100~100  白色色阶
blacks       : -100~100  黑色色阶
color_temp   : -100~100  色温 (负=冷/蓝, 正=暖/黄)
tint         : -100~100  色调 (负=绿, 正=洋红)
saturation   : -100~100  饱和度
vibrance     : -100~100  自然饱和度
texture      : -100~100  纹理/磨皮
clarity      : -100~100  清晰度
dehaze       : -100~100  去雾
grain        : 0~100     颗粒
fade         : 0~100     褪色
vignette     : -100~100  暗角
sharpness    : -100~100  锐化
skin_smooth  : 0~100     美颜磨皮 (仅人像)
skin_whiten  : 0~100     美颜美白 (仅人像)
```

### 可选参数（LR 专业校准，仅 lightroom 工具使用）
```
calibration_red_hue     : -100~100  红原色色相
calibration_red_sat     : -100~100  红原色饱和度
calibration_green_hue   : -100~100  绿原色色相
calibration_green_sat   : -100~100  绿原色饱和度
calibration_blue_hue    : -100~100  蓝原色色相
calibration_blue_sat    : -100~100  蓝原色饱和度
```

## 二、数据采集方法

### 方法1：小红书/抖音 手动采集（产出: 20条/小时）
1. 搜索关键词: `醒图参数` `Lr预设` `美图调色` `滤镜参数`
2. 找到参数截图 → OCR 提取 → 录入 JSONL
3. 推荐 OCR 工具: PaddleOCR, 微信截图OCR
4. 录入后需人工验证参数是否合理

### 方法2：LR 预设包批量导入（产出: 100+条/分钟）
1. 下载公开 LR 预设包 (PresetLove, FixThePhoto 等)
2. 运行 `python scripts/xmp_parser.py --dir ./presets --output lr_presets.jsonl`
3. 转换后的 JSONL 合并到 `data/presets.jsonl`
4. 补充分类和标签后再重新导入向量库

### 方法3：用户贡献回流（上线后自动）
1. 用户上传参考图 → 匹配失败 → AI 生成建议参数
2. 用户采纳参数后修图 → 确认效果满意
3. 该参数自动写入 `data/community_presets.jsonl`
4. 管理员审核后合并到主库

## 三、预设添加步骤

```bash
# 1. 编辑 data/presets.jsonl，添加新的预设行

# 2. 重新导入到向量数据库
python scripts/import_presets.py --reset

# 3. (可选) 如果新增了 LR 预设，先解析
python scripts/xmp_parser.py --dir ./downloaded_lr_presets --output new_presets.jsonl

# 4. 验证导入结果
python -c "
from scripts.import_presets import query_demo
query_demo()
"
```

## 四、数据质量标准

- 参数必须是区间参考值，而非绝对精确值
- 每个预设至少标记1个分类、3个标签
- 来源字段必须填写，便于追溯和审查
- 人像预设必须有 skin_smooth 和 skin_whiten 参数
- 非人像预设 skin_smooth/whiten 设为 0
- 同一风格在不同工具下应有对应条目（如"清透奶油肌"在醒图、美图、LR 分别有记录）

## 五、工具代码对照
| 代码 | 工具名 | 说明 |
|------|--------|------|
| xingtu | 醒图 (Xingtu) | 最主流手机修图APP |
| meitu | 美图秀秀 (Meitu) | 第二主流 |
| lightroom | Adobe Lightroom | 专业调色 |
| vsco | VSCO | 胶片滤镜 |
