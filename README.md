# HT25D 2.5D 数字人与换装全链路 AI 技能包

一套面向 AI 编程代理（Antigravity / Workspace Skills 标准）的 **HT25D 类 Live2D 2.5D 交互数字人与换装全链路技能包**，完整沉淀从立绘生成、人工审图、分层蒙皮、鞋底与外缘 RGB 去白边、动作合理性审查、WebGL 自动化质检到原子替换部署的实战流程与 17 条避坑规范。

## 目录结构

```text
ht25d-avatar-pipeline/
├── SKILL.md                             # 技能主入口（四阶段流程 + 人工审图关卡 + 9 项质检门禁）
├── references/
│   ├── art-prompts.md                   # 对称 A-pose 全身图与 3×3 表情口型表提示词模板（含真人写实还原约束）
│   └── ht25d-spec-and-pitfalls.md       # HT25D 清单格式规范 + 17 类实战视觉/引擎/部署坑点对照表
└── scripts/
    ├── qa_render_ht25d.py               # 自动化 WebGL 质检脚本（绿幕分层 + 实景 4 姿态 + 暗底去白边 + 动作审查）
    └── deploy_outfit_atomic.py          # 生产服装包原子替换与 SHA256 核验脚本
```

## 核心流程

1. **立绘与表情表生成 + 强制人工审核**：对称 A-pose 纯白底全身图 + 同脸锁定 3×3 表情口型表（OpenCV 模板对齐分 ≥ 0.94），出图后必须经人工审核确认再进入绑定。
2. **分层蒙皮与零白边打包**：统一蒙皮躯干 `character.png` + 独立刚性旋转双臂 `arm_l`/`arm_r` + 物理摆动发丝/轻纱 + 棚拍地面阴影清理 + Voronoi 前景 RGB 去污染。
3. **9 项视觉与动作自动化质检（`scripts/qa_render_ht25d.py`）**：自动输出 2× 绿幕分层诊断图、4× 实景多姿态近景图、说话/惊讶面部近景图、暗炭底（`#1b1d24`）全身/脚底白边审计图，以及 `audit_motions()` 动作幅度与角速度审查。
4. **原子替换部署（`scripts/deploy_outfit_atomic.py`）**：无停机替换线上模型/服装并逐文件校验 SHA256。

## 安装使用

将 `ht25d-avatar-pipeline/` 目录复制到你项目根目录的 `.agents/skills/` 下即可被 AI 代理自动发现：

```bash
mkdir -p .agents/skills
cp -r ht25d-avatar-pipeline .agents/skills/
```

## 示例开源模型

- 胡桃豪华泳装 HT25D 开源成品包：[hutao-swimsuit-ht25d](https://github.com/zhangyuefeng-love-hutao/hutao-swimsuit-ht25d)

## 开源协议

MIT License © 2026 张越峰 (Zhang Yuefeng)
