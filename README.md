---
title: 戏韵智传
emoji: 🎭
colorFrom: red
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# 戏韵智传：保定老调学唱陪练

手机网页应用，分“讲、示、练、评”四页。**AI 只做练习辅助，不替代传承人教学。**
内置示例是程序生成的**演示用合成音**（占位字），不是真实唱段。

## 启动
需要 Docker Compose 2.24 以上。

1. `cp .env.example .env`，把 `SITE_HOST` 改成电脑的局域网 IP。要用大模型再填 `LLM_API_KEY`、`LLM_MODEL`。
2. `docker compose up --build`
3. 手机连同一 Wi‑Fi，打开 `https://<SITE_HOST>`。自签证书会告警，选择继续访问。

若手机不能录音，安装根证书：`docker compose cp frontend:/data/caddy/pki/authorities/local/root.crt .`，发到手机安装。iPhone 还需在“设置 > 通用 > 关于本机 > 证书信任设置”里启用。

## 大模型
先测所选模型支持哪种工具调用，把结果填入 `LLM_TOOL_MODE`，再重启：

    docker compose run --rm backend python scripts/check_llm.py

不填 key 或断网时为离线模式：“讲”直接列知识条目，“评”用固定话术。

## 测试

    docker compose run --rm backend python -m pytest -q tests

## 不用 Docker 开发
需要 Python 3.11、Node 22、FFmpeg。先建好 `.env`。

    pip install -r backend/requirements.txt
    python backend/scripts/make_demo.py
    cd backend && uvicorn app.main:app --env-file ../.env
    cd frontend && npm ci && npm run dev    # 另开一个终端

## 导入真实范唱（须已获授权）
把音频和标注放进 `data/import/`，然后：

    docker compose exec backend python scripts/import_piece.py my_piece /srv/data/import/a.wav /srv/data/import/a.json

标注格式（时间单位秒，一个字可有多个音符）：

    {"title": "选段名", "bpm": 72, "banshi": "板式名", "lines": [
      {"line_no": 1, "part": "上句", "chars": [
        {"text": "字", "notes": [{"midi": 62, "start": 0.5, "end": 1.2}]}]}]}

## 补充知识
编辑 `knowledge/*.md`，每条以 `## 编号 标题` 开头，保存即生效。只写核实过的内容。

## 评分公式
- 音高偏差 d（音分）：整体移调补偿后，DTW 对齐帧差的中位数。超过 30 判偏高或偏低。
- 起音偏差 t（拍）：校正整体速度（0.8–1.25 倍内）和起唱延迟后的残差。超过 1/8 判抢拍或拖拍。
- 分数 = 100 × (1 − p × (0.5 + 0.5s))。p 是超阈值字数占比，s 是这些字的平均严重度。
- 严重度：音准 min((|d|−30)/170, 1)，节奏 min((|t|−0.125)/0.375, 1)，未检出记 1。

## 隐私与合规
- 录音只存在运行本项目的电脑 `data/user/`，按匿名设备 ID 隔离（不是账号系统）。页面底部可一键删除录音和记录。
- 录音本身不发给大模型，只发评测数值。
- API key 只放 `.env`，不进仓库。只使用公开或已授权素材。

## 已知局限
- 只在合成音和虚拟麦克风上验证过。真人的滑音、颤音、连唱需用授权录音调阈值。
- 大模型可能说出引用之外的内容。代码只保证查无资料时回“资料中没有”，并核对数字。
- 念白只回听，不打分。

## 数据来源
- `knowledge/`：项目方提供的事实。编号与“河西调”起源可在[中国非物质文化遗产网](https://www.ihchina.cn/project_details/13455/)核对。
- `data/pieces/demo`、`data/demo_takes`：程序合成，不含第三方素材。
- 模型：仓库不含模型权重；大模型由使用者在 `.env` 指定。音高提取用 librosa 的 pYIN 算法。

## 第三方软件
系统与镜像：FFmpeg（LGPL/GPL）、libsndfile（LGPL-2.1）、Caddy（Apache-2.0）、`python:3.11-slim`、`node:22-slim`、`caddy:2-alpine`。
直接依赖如下，传递依赖见 `frontend/package-lock.json` 和安装日志。

- faiss-cpu 1.16.1（MIT）
- fastapi 0.169.1（MIT）
- httpx 0.29.0（BSD-3-Clause）
- librosa 0.11.0（ISC License (ISCL)）
- numpy 2.4.6（BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0）
- pytest 9.2.0（MIT）
- python-dotenv 1.2.5（BSD-3-Clause）
- python-multipart 0.0.37（Apache-2.0）
- scipy 1.17.1（BSD License）
- soundfile 0.14.0（BSD License）
- uvicorn 0.58.0（BSD-3-Clause）
- react 19.3.1（MIT）
- react-dom 19.3.1（MIT）
- @types/react 19.3.4（MIT）
- @types/react-dom 19.3.0（MIT）
- @vitejs/plugin-react 6.4.0（MIT）
- typescript 7.1.2（Apache-2.0）
- vite 8.4.6（MIT）
