# HT25D Avatar Pipeline Skill

简体中文（默认） | [English](#english)

一套面向 AI 编程代理（Antigravity / Workspace Skills 标准）的 **HT25D 类 Live2D 2.5D 交互数字人与换装全链路技能包**，完整沉淀从立绘生成、人工审图、分层蒙皮、RGB 边缘去白边、WebGL 自动化质检到原子替换部署的实战流程与 16 条避坑规范。

## 目录结构

```text
ht25d-avatar-pipeline/
├── SKILL.md                             # 技能主入口（四阶段流程 + 人工审图关卡 + 8 项质检门禁）
├── references/
│   ├── art-prompts.md                   # 对称 A-pose 全身图与 3×3 表情口型表提示词模板（含真人写实还原约束）
│   └── ht25d-spec-and-pitfalls.md       # HT25D 清单格式规范 + 16 类实战视觉/引擎/部署坑点对照表
└── scripts/
    ├── qa_render_ht25d.py               # 自动化 WebGL 质检脚本（绿幕分层 + 实景 4 姿态 + 暗底全身/脚底去白边核验）
    └── deploy_outfit_atomic.py          # 生产服装包原子替换与 SHA256 核验脚本
```

## 安装到项目

将 `ht25d-avatar-pipeline/` 目录复制到你的仓库根目录的 `.agents/skills/` 下即可被自动发现：

```bash
mkdir -p .agents/skills
cp -r ht25d-avatar-pipeline .agents/skills/
```

---

<a id="english"></a>
## English

An end-to-end Workspace Skill for AI coding agents covering the full **HT25D (Live2D-like 2.5D interactive avatar)** production workflow:

1. **Artwork Generation & Mandatory Human Review Gate**: symmetrical A-pose full-body generation + face-locked 3×3 expression/lip-sync sheet (≥0.94 OpenCV template alignment) with explicit human review stops.
2. **Layering, Rigging & Zero-White-Fringe Packaging**: unified skinned torso + independent rigid arms, studio floor-shadow removal, Voronoi nearest-foreground RGB edge decontamination, and chin-safe expression masking.
3. **Automated WebGL Visual QA (`scripts/qa_render_ht25d.py`)**: 2× green-screen layer breakdown, 4× live-backdrop multi-pose closeups (`idle`, `greet`, `cheer`, `shy`), speaking/surprise face check, and dark-charcoal (`#1b1d24`) full-body & shoe-sole white-fringe audit.
4. **Atomic Deployment (`scripts/deploy_outfit_atomic.py`)**: zero-downtime outfit replacement with SHA256 verification.

## License

MIT License © 2026 Zhang Yuefeng
