# 滤镜反向工程 (Filter Reverse Engineering)

上传参考图 → AI 拆解调色特征 → 匹配预设库 → 输出可操作的修图参数。

## 这是什么

在社交媒体上看到喜欢的修图风格，想知道具体怎么调？

这个工具用 **CV 算法 + 多模态 AI** 把一张参考图的调色特征"解剖"成 19 个客观参数（亮度、对比度、色温、饱和度、颗粒感等），在 200+ 条预设库中匹配最接近的，输出可直接在醒图/美图秀秀/Lightroom/VSCO 中套用的参数。

## 效果

[上传图片] → [AI 分析 + CV 提取] → [匹配预设] → [参数输出]

## 项目结构

```
backend/
  main.py          FastAPI 入口 (7 个 API)
  cv_features.py   CV 特征提取 (19 维调色参数)
  multimodal.py    多模态 AI 识图 (GPT-4o / 豆包)
  matcher.py       匹配引擎 (标签 + 向量混合评分)
  generator.py     输出生成 (Markdown / JSON / XMP)
  models.py        数据模型
  config.py        配置管理

frontend/
  index.html       单页 Web 界面

data/
  presets.jsonl    201 条预设参数库

scripts/
  import_presets.py  构建 FAISS 向量索引
  xmp_parser.py      解析 Lightroom .xmp 预设
  gen_rich_data.py   生成更多预设数据
```

## 快速启动

```bash
# 1. 安装依赖
pip install -r backend/requirements.txt

# 2. 配置 .env
cp .env.example .env
# 编辑 .env，填入 VISION_PROVIDER 和 API Key
# 支持 OpenAI GPT-4o 或 字节跳动豆包 Vision

# 3. 构建向量索引
python scripts/import_presets.py --reset

# 4. 启动
uvicorn backend.main:app --reload --port 8080

# 5. 打开浏览器
# http://localhost:8080
```

## API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/analyze` | POST | 上传图片，返回匹配结果 |
| `/api/presets` | GET | 预设列表 |
| `/api/presets/{id}` | GET | 预设详情 |
| `/api/download/{id}` | GET | 下载 JSON 预设 |
| `/api/download/{id}/xmp` | GET | 下载 LR .xmp 预设 |
| `/api/stats` | GET | 统计信息 |
| `/api/health` | GET | 健康检查 |

## 匹配原理

1. **CV 提取**：用 OpenCV 从图片像素直接计算亮度、对比度、色温、饱和度等 19 维参数
2. **AI 识别**：多模态模型识别图片类型、风格标签、主导颜色
3. **混合评分**：分类匹配 + 标签匹配 + 关键词匹配 + 向量匹配 + 风格偏好加权
4. **Top-K 输出**：返回匹配度最高的 3 个预设及其完整参数

## 预设库

201 条，覆盖：
- 工具：醒图(89) / 美图秀秀(58) / Lightroom(43) / VSCO(11)
- 品类：人像 / 风景 / 美食 / 夜景 / 街拍 / 室内
- 风格：清透奶油肌 / 韩系水光 / ins冷白 / 日系清新 / 复古胶片 / 赛博 ...

## License

MIT
