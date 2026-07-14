#!/usr/bin/env python3
import os, json, re, sys, time
from pathlib import Path

SKILL_HOME = Path(os.path.expanduser("~\\.codex\\skills"))
SYSTEM_DIR = SKILL_HOME / ".system"
OUTPUT_DIR = Path("C:\\Users\\AXTON\\Desktop\\codex_skill_dir")
REGISTRY_FILE = OUTPUT_DIR / "skill-registry.json"
OUTPUT_FILE = OUTPUT_DIR / "skills-dictionary.md"
PLUGIN_DIRS = []

_plugin_cache = Path(os.path.expanduser("~\\.codex\\plugins\\cache"))
if _plugin_cache.exists():
    for provider in _plugin_cache.iterdir():
        if provider.is_dir():
            for version in provider.iterdir():
                skills_dir = version / "skills"
                if skills_dir.exists():
                    PLUGIN_DIRS.append(skills_dir)

def extract_desc(lines):
    in_yaml = False
    for line in lines:
        s = line.strip()
        if s == "---":
            in_yaml = not in_yaml
            continue
        if in_yaml or s.startswith("#") or s.startswith("`") or len(s) < 15:
            continue
        if s.startswith(">"):
            continue
        s = re.sub(r"\*\*", "", s)
        s = re.sub(r"<[^>]+>", "", s)
        if len(s) > 200:
            s = s[:200] + "..."
        return s
    return ""

def scan_skills():
    seen = set()
    result = {}
    def _add(name, source, skill_md):
        if name in seen:
            return
        seen.add(name)
        with open(skill_md, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        fm_name = name
        if lines and lines[0].strip() == "---":
            for line in lines[1:]:
                if line.strip() == "---":
                    break
                m = re.match(r"name:\s*(.+)", line)
                if m:
                    fm_name = m.group(1).strip()
                    break
        desc = extract_desc(lines)
        result[fm_name] = {"name": fm_name, "dir": name, "source": source, "desc": desc, "path": str(skill_md), "added_at": int(time.time())}
    for d in sorted(os.listdir(SKILL_HOME)):
        dpath = SKILL_HOME / d
        if not dpath.is_dir() or d == ".system":
            continue
        sm = dpath / "SKILL.md"
        if sm.exists():
            _add(d, "User", sm)
    if SYSTEM_DIR.exists():
        for d in sorted(os.listdir(SYSTEM_DIR)):
            dpath = SYSTEM_DIR / d
            if not dpath.is_dir():
                continue
            sm = dpath / "SKILL.md"
            if sm.exists():
                _add(d, "System", sm)
    for pdir in PLUGIN_DIRS:
        if pdir.exists():
            for d in sorted(os.listdir(pdir)):
                dpath = pdir / d
                if not dpath.is_dir():
                    continue
                sm = dpath / "SKILL.md"
                if sm.exists():
                    _add(d, "Plugin", sm)
    for root, dirs, files in os.walk(str(SKILL_HOME)):
        if ".codex" in root:
            continue
        for f in files:
            if f != "SKILL.md":
                continue
            fpath = Path(root) / f
            parent = fpath.parent.name
            gp = fpath.parent.parent.name
            if parent == gp:
                continue
            key = gp + "/" + parent
            if key in seen:
                continue
            _add(key, "User-Nested", fpath)
    return result

def load_registry():
    if REGISTRY_FILE.exists():
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_registry(registry):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(registry, f, ensure_ascii=False, indent=2)

def sync():
    scanned = scan_skills()
    registry = load_registry()
    now = int(time.time())
    new_skills = []
    existing_subscribed = sum(1 for v in registry.values() if v.get("status") == "subscribed")
    for name, info in scanned.items():
        if name not in registry:
            info["status"] = "subscribed" if existing_subscribed == 0 else "new"
            info["seen_at"] = now
            registry[name] = info
            new_skills.append(name)
        else:
            existing = registry[name]
            for k, v in info.items():
                if k not in ("status", "seen_at"):
                    existing[k] = v
            if "status" not in existing:
                existing["status"] = "subscribed"
            if "seen_at" not in existing:
                existing["seen_at"] = now
    for name in list(registry.keys()):
        if name not in scanned:
            registry[name]["status"] = "removed"
    save_registry(registry)
    return registry, scanned, new_skills

def subscribe(name, registry):
    if name in registry:
        registry[name]["status"] = "subscribed"
        save_registry(registry)
        return True
    return False

def unsubscribe(name, registry):
    if name in registry:
        registry[name]["status"] = "unsubscribed"
        save_registry(registry)
        return True
    return False

def guess_category(name, desc):
    nl = name.lower()
    M = [
        ("系统与元技能", ["skill-dev", "skill-improv", "skill-quality", "skill-create", "skill-insta", "plugin-struct", "plugin-create", "hook-dev", "mcp", "command-dev", "agent-ident", "architecture", "daily-coding", "expression", "autoskill", "skill-manager", "imagegen", "openai-doc", "skill-creator", "skill-install", "pi-agent", "control-in-app"]),
        ("开发工具", ["bug-detective", "code-review", "verification", "git-workflow", "planning", "uv-package", "get-available", "webapp-test"]),
        ("生物信息学", ["biopython", "bioservice", "gget", "arboreto", "cobra", "scikit-bio", "phylogenetic", "ete", "pathway", "lamindb", "geniml", "gtars", "polars-bio", "primekg", "bulk-rnaseq", "pydeseq2", "deeptools", "anndata"]),
        ("单细胞组学", ["scanpy", "scvelo", "scvi", "cellxgene"]),
        ("基因组学", ["pysam", "tiledb", "pacso", "dnanexus", "nextflow", "onekg", "latch", "onekgpd"]),
        ("蛋白结构与模拟", ["esm", "diffdock", "molecular-dynamics", "glyco", "tamarind", "rowan", "adaptyv"]),
        ("化学信息学与药物发现", ["rdkit", "datamol", "molfeat", "medchem", "deepchem", "torchdrug", "pytdc", "depmap", "pyopenms", "matchms"]),
        ("临床与医学", ["clinical", "treatment", "iso-13485", "pyhealth", "pydicom", "imaging-data"]),
        ("神经科学与影像", ["neuro", "brain", "bids", "flowio", "omero", "histolab", "pathml", "neurokit", "neuropixels"]),
        ("实验室自动化", ["ginkgo", "pylabrobot", "opentrons", "benchling", "protocolsio", "labarchive"]),
        ("知识管理与文献", ["paper-lookup", "paper-search", "research-lookup", "exa-search", "parallel-web", "citation", "literature-review", "database-lookup", "paperzilla", "paper-self", "daily-paper", "zotero", "obsidian", "markdown-mermaid", "liteparse", "markitdown", "open-notebook", "defuddle", "bgpt", "pdf", "paper-lookup"]),
        ("物理与量子", ["astropy", "cirq", "qiskit", "pennylane", "qutip", "sympy", "fluidsim", "matlab"]),
        ("地球科学", ["geo"]),
        ("材料科学", ["pymatgen"]),
        ("学术写作与发表", ["nature", "scientific-writing", "ml-paper", "writing-anti", "doc-co", "docx", "pptx", "xlsx", "latex", "poster", "publication-chart", "research-grant", "research-ideation", "results-analysis", "results-report", "review-response", "scholar-evaluation", "venue-template", "post-accept", "brainstorm", "scientific-brain", "peer-review"]),
        ("可视化与图表", ["visualization", "seaborn", "matplotlib", "scientific-schematics", "scientific-slides", "infographics", "publication-chart"]),
        ("数据科学与机器学习", ["scikit-learn", "polars", "dask", "vaex", "zarr", "umap", "networkx", "shap", "exploratory", "kaggle", "aeon", "timesfm", "hypogenic", "hypothesis", "arbor", "stable-baselines", "pufferlib", "hugging-science"]),
        ("深度学习", ["pytorch", "transformers", "torch-geometric", "optimize-gpu", "modal", "optimize-for-gpu"]),
        ("统计与实验设计", ["statistical-analysis", "statistical-power", "statsmodels", "pymc", "pymoo", "scikit-survival", "experimental-design", "critical-think", "simpy"]),
        ("前端与设计", ["frontend", "generate-image", "web-design", "ui-ux", "consciousness", "what-if", "dhdna", "market-research"]),
        ("其他", ["usfiscal", "zotero-mcp"]),
    ]
    for cat, keywords in M:
        for k in keywords:
            if k in nl:
                return cat
    return "其他"

# Chinese descriptions for all known skills
DESC_ZH = {
    "adaptyv": "Adaptyv Bio 云端蛋白质工程平台。通过 REST API 提交氨基酸序列，远端实验室自动完成表达、纯化和功能测定，返回定量实验数据。适用于蛋白质定向进化、突变体筛选和序列-功能关系建模",
    "aeon": "基于 scikit-learn 接口的时间序列机器学习工具包。支持单变量/多变量分类、回归、聚类、异常检测和距离度量，内置 100+ 算法实现，兼容 sklearn Pipeline 和 GridSearchCV",
    "agent-identifier": "对话元信息声明工具。在每次 Codex 会话开头自动输出当前使用的 Agent 名称、能力范围与版本号，帮助用户确认 AI 助手的身份和可用功能集",
    "anndata": "单细胞/多组学数据标准容器库。核心 AnnData 对象以 .h5ad 格式存储，X 矩阵存储观测数据，obs 表存细胞级元数据，var 表存基因级元数据，obsm/varm 存降维和嵌入结果",
    "arbor": "自主优化循环引擎。给定初始产物（代码、模型、超参）和客观度量指标（准确率、速度、成本），自动迭代生成变体、执行评估、保留优胜者，直到收敛或达到时间预算上限",
    "arboreto": "基因调控网络推断工具。基于 GRNBoost2（Gradient Boosting + 特征重要性）从单细胞转录组表达矩阵推断转录因子-靶基因调控关系，输出有权重的调控网络边列表",
    "architecture-design": "软件系统架构设计全面指导。覆盖需求分析、架构模式选择（微服务/单体/事件驱动）、技术栈评估、接口设计、部署拓扑、可扩展性和安全性考量，具备架构决策记录模板",
    "astropy": "天文学核心 Python 生态系统。提供天文坐标转换（ICRS/Galactic/AltAz）、时间系统（JD/MJD/ISO）、FITS 文件读写、WCS 世界坐标映射、天文单位与常数，以及模型拟合和可视化",
    "autoskill": "自动化 Skill 发现系统。通过 screenpipe 守护进程实时捕获屏幕活动，对工作流进行聚类分析，与现有 200+ Skill 做语义匹配，对未覆盖的重复工作流自动起草新 Skill 或编排复用现有 Skill",
    "benchling-integration": "Benchling 生命科学云平台集成。程序化访问 DNA/RNA/AA 序列、质粒图谱、引物、菌株等注册实体，支持电子实验记录本的读写、库存管理和工作流自动化触发",
    "bgpt-paper-search": "BGPT 科学论文搜索引擎。基于 MCP 协议的远程检索服务，索引从原始实验数据（基因表达、蛋白结构、临床记录）中提取的结构化论文信息，支持跨实验类型和生物领域的精确查询",
    "bids": "脑成像数据结构标准。定义 MRI/fMRI/DTI/EEG/MEG 等神经影像数据的标准化文件夹层级和命名规范，配套 JSON 元数据文件描述采集参数、任务设计和被试信息，确保跨工具链可互操作",
    "biopython": "生物信息学瑞士军刀。覆盖序列读写（FASTA/GenBank/Swiss-Prot）、双序列/多序列比对、BLAST 检索、系统发育树构建、PDB 蛋白结构解析、基因本体富集分析和 motif 扫描等 50+ 模块",
    "bioservices": "生物信息学 Web 服务聚合客户端。统一接口访问 KEGG、UniProt、ChEBI、BioModels、Reactome、STRING、PSICQUIC 等 40+ 主流数据库，自动处理 REST/SOAP 调用、分页和速率限制",
    "bug-detective": "系统化代码调试方法论。从症状收集（错误信息/堆栈跟踪/复现步骤）到假设生成（二分定位/变更回溯/因果分析）到验证修复（最小复现用例/回归测试）的完整调试循环",
    "bulk-rnaseq": "完整 bulk RNA-seq 分析流水线。从 FASTQ 质控、基因组比对（STAR/HISAT2）、定量（featureCounts/Salmon）、标准化（DESeq2/edgeR）、差异表达到功能富集（GO/KEGG/GSEA）的一站式分析",
    "cellxgene-census": "CZ CELLxGENE 数据普查接口。通过 Python API 直接访问超 5000 万细胞的标准化单细胞数据集，支持按组织、疾病、物种、性别和实验方法筛选，数据以 TileDB 格式版本化管理",
    "cirq": "Google 量子计算框架。提供量子电路的可视化构建、精确模拟和实机运行，支持门操作分解、噪声模型注入、变分量子算法（VQE/QAOA）和量子纠错码的原型开发",
    "citation-management": "文献引用全生命周期管理。覆盖文献检索与收集策略、去重与筛选流程、引用格式自动生成、与 Zotero/Mendeley/EndNote 的协作集成，以及在论文写作中保持一致引用风格的检查清单",
    "citation-verification": "论文引文准确性核验工具。逐条检查每条参考文献的引用目的与原文内容是否匹配、DOI/PMID 是否有效、是否遗漏关键文献或过度自引，生成引文质量审计报告",
    "clinical-decision-support": "临床决策支持文档生成器。根据药物/器械/生物标志物特征与目标适应症，自动生成结构化的 CDS 文档，包含适应人群、禁忌症、药物相互作用、剂量调整、监测指标和证据等级评述",
    "clinical-reports": "临床报告专业撰写规范。涵盖病历、出院小结、会诊记录、临床试验报告的标准格式要求，强调医学术语精确性、逻辑连贯性、合规性检查和数据脱敏处理",
    "cobrapy": "代谢网络约束建模库。基于基因组规模代谢模型，执行通量平衡分析、基因敲除模拟、最小培养基预测、代谢工程靶点识别，支持加载 BiGG/ModelSEED 模型库并转换为 SBML/JSON 格式",
    "code-review-excellence": "深度代码审查框架。按正确性、安全性、性能、可维护性四个维度逐层审查，提供问题分级（阻断/严重/建议）、改进方案和代码示例，支持自动化静态分析工具结果的人工复核",
    "command-development": "Codex 自定义命令开发标准。定义命令的触发关键词、参数约束、错误处理和权限模型，规范命令输出的格式和错误码，提供命令的版本管理和废弃策略",
    "consciousness-council": "多视角结构化辩论系统。对任意问题分配多个独立角色（乐观者/悲观者/创新者/实用主义者/伦理学家），各自独立论证后再进行跨视角交叉辩论，最终输出带分歧点的综合结论",
    "daily-coding": "每日编程训练助手。根据用户的技术栈和学习目标自动生成每日编程任务，覆盖算法、设计模式、框架实践等主题，追踪进度并提供错题回顾和薄弱点强化",
    "daily-paper-generator": "每日学术论文简报生成器。自动抓取 arXiv/bioRxiv/medRxiv 等预印本平台的最新论文，按用户设定的关键词和研究领域智能筛选排序，生成带摘要翻译和亮点标注的每日推送",
    "dask": "弹性并行计算框架。以 NumPy/Pandas 兼容的 API 将单机计算无缝扩展到多核和分布式集群，支持惰性计算图调度、动态任务分配和核外数据处理，处理 TB 级数据无需全部加载到内存",
    "database-lookup": "跨数据库联邦检索接口。统一查询 PubMed、Crossref、Semantic Scholar、OpenAlex、DataCite 等学术数据库，支持布尔运算符、字段限定和日期范围筛选，返回去重合并的结构化结果",
    "datamol": "分子处理轻量抽象层。基于 RDKit 提供链式 API 操作分子对象——标准化、互变异构体枚举、构象生成、3D 对齐、药效团匹配、SA 分数和 QED 药物相似性计算，一行代码完成复杂分子变换流水线",
    "deepchem": "化学/生物 ML 应用框架。内置 MoleculeNet 基准数据集、DeepChem Featurizers 分子特征化器、图卷积/Transformer/LSTM 模型架构，以及分子对接评分、ADMET 预测和药物重定向的完整工作流",
    "deeptools": "高通量测序信号分析套件。bamCoverage 生成 bigWig 覆盖轨道、computeMatrix 提取基因组区域信号矩阵、plotHeatmap/plotProfile 绘制 TSS/TES 附近信号热图和剖面图，支持 ChIP-seq/ATAC-seq/RNA-seq 等多种数据类型",
    "defuddle": "非结构化科学文本解析引擎。从 PDF/HTML/纯文本中自动识别和提取表格数据、实验参数、数值结果和统计指标，输出结构化 JSON，支持自定义提取规则和领域专属模式匹配",
    "depmap": "癌症依赖图谱数据分析。通过 DepMap Portal API 访问全基因组 CRISPR/RNAi 筛选数据，查询特定基因在 1000+ 癌细胞系中的依赖性评分、共依赖性网络和药物敏感性相关性分析",
    "dhdna-profiler": "文本作者认知指纹提取器。分析任意英文文本的 50+ 语言特征维度——词汇复杂度、句式多样性、逻辑连接模式、情感倾向、论证风格，生成可比较的认知画像档案",
    "diffdock": "扩散模型分子对接工具。使用评分扩散生成模型预测小分子配体与蛋白质口袋的 3D 结合构象，输出多构象排序、结合自由能估算和置信度评分，支持自定义蛋白口袋位置或全蛋白盲对接",
    "dnanexus-integration": "DNAnexus 云生物信息平台集成。通过 dx-toolkit 和 API 构建/部署可执行 Applets，管理项目和权限，发起大规模并行分析任务，处理来自 1000 Genomes、UK Biobank 等公共数据集的 PB 级数据",
    "doc-coauthoring": "结构化协作文档创作流程。引导多轮对话逐步明确文档目标、受众、大纲和关键论点，分配章节撰写顺序，内置版本合并和冲突解决策略，输出可追踪反馈的记录审阅链",
    "docx": "Microsoft Word .docx 文档处理工具。通过 python-docx 实现段落/表格/图片/页眉页脚的创建与编辑，样式模板（标题/正文/引用）的应用与修改，以及 .docx 与 Markdown 的双向转换",
    "esm": "Meta 蛋白质语言模型家族。ESM-2 系列模型（8M-15B 参数）将氨基酸序列编码为高维嵌入表示，用于零样本突变效应预测、同源序列检索、结构预测辅助和蛋白功能位点标注",
    "etetoolkit": "系统发育树全面分析工具包。支持 Newick/Nexus/PhyloXML 格式树的读写，提供树的剪枝、合并、重根和拓扑比较操作，内建 NCBI Taxonomy 物种分类数据库的自动查询和树节点标注",
    "exa-search": "Exa 语义搜索引擎客户端。以自然语言查询方式检索全球网页、学术论文和新闻内容，利用嵌入向量相似度而非关键词匹配进行语义级检索，支持站点过滤、日期范围和内容类型限定",
    "experimental-design": "实验设计方法论框架。系统覆盖 Fisher 三原则（随机化/重复/区组化）、因子设计、样本量功效计算、多重比较校正策略，以及如何撰写可复现的实验方案和预注册分析计划",
    "exploratory-data-analysis": "探索性数据分析综合框架。从数据加载后的初步审视（缺失值/异常值/分布形态）到变量关系探索（配对散点/相关性矩阵/分组聚合），结合自动统计摘要和可视化推荐生成探索报告",
    "expression-skill": "Codex 对话风格调节元技能。控制回复的详细程度、正式程度、语言风格（技术/通俗/幽默）和回答结构（要点式/叙述式/问答式），支持在对话中随时切换和微调",
    "flowio": "流式细胞术数据读取库。解析 Flow Cytometry Standard 文件，提取荧光通道值、补偿矩阵、门控定义和采集参数，输出为 NumPy 数组或 pandas DataFrame 供下游分析",
    "fluidsim": "高性能计算流体力学框架。面向对象的 Python API 封装了伪谱法和有限差分求解器，支持 2D/3D 不可压缩 Navier-Stokes 方程、旋转/分层流体和磁流体力学模拟，自动并行和 GPU 加速",
    "frontend-design": "生产级前端界面设计指南。从视觉层次和信息架构出发，涵盖色彩系统构建、排版尺度、组件状态管理、响应式断点和微交互动效，强调打造避免 AI 审美同质化的独特品牌风格",
    "generate-image": "AI 图像生成与编辑。通过 OpenRouter API 访问 FLUX.2 Pro、Gemini 3.1 Flash 等模型，支持文生图、图生图、修复、外扩、风格迁移和批量生成，自动选择最佳模型并优化提示词",
    "geniml": "基因组区间机器学习库。将 BED 文件中的基因组区域转化为可用于 ML 的特征矩阵，提供区域嵌入（region2vec）、相似性搜索、分类和聚类功能，适用于增强子/启动子/ChIP-seq 峰值分类",
    "geomaster": "地球空间科学全能工具。融合 GIS 矢量分析、卫星遥感影像处理（Sentinel/Landsat）、DEM 地形分析、空间插值、地统计和空间机器学习模型，覆盖土地利用分类到气候建模",
    "geopandas": "地理空间 DataFrame 扩展。在 pandas DataFrame 基础上添加 geometry 列存储点/线/面要素，支持空间连接、缓冲区分析、叠加操作和坐标系转换，无缝衔接 shapely/fiona/pyproj",
    "get-available-resources": "Codex 运行时资源查询工具。列出当前环境可用的所有 tool、plugin、connector 和 MCP 服务端点，显示每个资源的名称、描述、参数模式和调用方法",
    "gget": "基因组数据库统一检索工具。一行命令访问 Ensembl 基因组注释、UniProt 蛋白信息、NCBI BLAST 序列比对、AlphaFold 蛋白结构预测、Enrichr 富集分析等 20+ 数据库，返回 pandas DataFrame 或 JSON",
    "ginkgo-cloud-lab": "Ginkgo Bioworks 云实验室接入。远程编程控制配备液体处理、培养、离心、PCR 的全自动实验线，通过 Python SDK 提交实验指令、监控运行状态和获取结构化结果数据",
    "git-workflow": "Git 团队协作规范。基于 Conventional Commits 提交格式（feat/fix/docs/refactor）+ 分支模型（GitHub Flow/Trunk-Based），覆盖 PR 创建、Code Review、Squash/Rebase 合并和语义化版本发布的全流程",
    "glycoengineering": "蛋白质糖基化工程工具。分析 N-连接/O-连接糖基化位点的序列上下文特征，预测突变对糖型分布的影响，设计引入/消除糖基化位点的氨基酸突变方案",
    "gtars": "基因组区间操作高性能工具箱。Rust 内核 + Python 绑定，提供 BED/GFF/BigWig 文件的极速读写、区间重叠/最近邻/窗口聚合查询和基因组注释统计，比纯 Python 实现快 10-100 倍",
    "histolab": "组织病理全切片图像分析。加载 SVS/NDPI 等格式的 WSIs，执行组织区域自动检测、细胞核分割、染色分离（H&E/IHC）、特征提取和机器学习分类，兼容 QuPath 注释导入",
    "hook-development": "Codex 事件钩子开发指南。定义在文件变更、命令执行、会话事件等时机触发的自定义逻辑，规范钩子的输入/输出契约、错误恢复策略和执行顺序优先级",
    "hugging-science": "Hugging Face 科学资源索引。语义化检索 HF Hub 上 10 万+ 科学数据集和模型，涵盖单细胞、蛋白质、化学、医学影像、天文等领域，提供数据集描述、大小、许可证和示例代码的 LLM 友好摘要",
    "hypogenic": "自动化因果假设生成引擎。从结构化数据中发现统计关联模式，结合因果推断方法（do-calculus/反事实推理）生成可测试的因果假设，输出假设陈述、检验方案和所需实验设计",
    "hypothesis-generation": "系统化科学假设生成框架。整合文献挖掘（LDA 主题建模/共现分析）和知识图谱遍历，从已知研究交叉缺口生成新颖科学假设，包含假设陈述、理论依据和支持证据的引用链",
    "imaging-data-commons": "NCI 影像数据共享平台查询。通过 idc-index 包查询 TCIA 托管的海量癌症影像数据——CT/MRI/PET 的 DICOM 原图和分割标注，支持按解剖部位、模态、疾病类型和采集参数筛选",
    "infographics": "信息图设计方法论。将复杂数据叙事转化为视觉层次清晰的信息图——数据到视觉编码的映射、布局网格系统、配色与字体层级、图标和插图的语义一致性和叙事节奏控制",
    "iso-13485-certification": "ISO 13485:2016 医疗器械质量管理体系认证准备。生成质量手册、程序文件、工作指导书和记录表格的完整文档套件，覆盖设计控制、风险管理、采购、生产和上市后监督各环节",
    "kaggle-learner": "Kaggle 竞赛和数据科学学习路径。提供按难度的渐进式教程——特征工程、模型调参、集成学习、交叉验证和提交技巧，覆盖表格/图像/文本/NLP 各类竞赛",
    "labarchive-integration": "LabArchives 电子实验笔记本集成。通过 API 程序化管理实验条目、附件和元数据，支持批量导入导出、模板创建、协作权限控制和记录的电子签名验证",
    "lamindb": "面向生物学的数据血缘原生湖。将原始数据、处理脚本、分析结果和模型通过有向无环图连接，自动追踪每个产出物对应的上游数据和代码版本，实现可重现的科学数据管理",
    "latchbio-integration": "Latch 生物信息学工作流平台。使用 Python 装饰器将函数注册为 Flyte 工作流节点，自动生成交互式参数表单、可视化 DAG 和资源监控仪表盘，一键部署和扩展",
    "latex-conference-template-organizer": "LaTeX 会议模板整理工具。解析官方会议模板 .zip 中的 .cls/.sty 文件和示例 .tex，自动提取必要文件并重组为干净的项目结构，生成可直接上传 Overleaf 的完整工程",
    "latex-posters": "LaTeX 学术海报设计。提供 beamerposter/tikzposter 等模板框架，自动处理多栏布局、图文混排、配色方案和尺寸规格，输出 A0/A1 等标准海报尺寸的高质量 PDF",
    "liteparse": "高性能文档结构解析器。使用计算机视觉和 NLP 技术从 PDF/扫描件/Word 文档中提取结构——目录层级、段落边界、表格数据和图表标题，输出 Markdown/JSON 格式的结构化文档树",
    "literature-review": "系统性文献综述方法论。按 PRISMA 标准执行从数据库检索策略制定、文献筛选流程、质量评估工具应用、数据提取表设计到 meta 分析和叙述性综合的完整综述工作流",
    "markdown-mermaid-writing": "Mermaid 图表绘制工具。在 Markdown 中使用简洁文本语法创建流程图、时序图、甘特图、类图、状态图和饼图，支持 GitHub/Notion/Obsidian 原生渲染",
    "market-research-reports": "市场研究报告撰写框架。覆盖行业概况、波特五力分析、SWOT、竞争格局图谱、TAM/SAM/SOM 市场规模估算和战略建议的结构化报告模板与分析工具集",
    "markitdown": "多格式文档转 Markdown 转换器。将 PDF、DOCX、PPTX、XLSX、HTML、CSV、JSON、XML 和图像文件统一转换为语义保留的 Markdown 格式，支持批量处理和自定义转换规则",
    "matchms": "质谱数据处理与比较库。导入 mzML/MSP/MGF 格式的质谱图，执行峰对齐、噪声过滤和归一化预处理，计算余弦相似度/修改余弦相似度进行谱图匹配，支持大规模谱库搜索和分子网络构建",
    "matlab": "MATLAB/GNU Octave 编程支持。代码编写规范、向量化性能优化、Simulink 建模指南、常见工具箱使用（信号处理/图像处理/优化/控制系统），以及 MATLAB-Python 混合编程和代码转换策略",
    "matplotlib": "Python 数据可视化基石。从基础折线/散点/柱状/饼图到高级热图/等高线/3D 表面绘制的完整 API，涵盖 Figure/Axes 架构、rcParams 全局样式配置、自定义 colormap 和动画制作",
    "mcp-integration": "MCP 协议集成开发指南。构建 MCP 服务器暴露自定义工具/资源/提示模板，实现客户端与服务器的双向 JSON-RPC 通信，处理身份认证、传输层配置和流式响应转发",
    "medchem": "药物化学分子筛选与优先级库。基于 Lipinski 五规则/Veber 规则/REOS 过滤器去除不适宜的化合物，计算可合成性分数和体内清除率预测，生成按多属性排序的候选分子优先列表",
    "ml-paper-writing": "顶级 ML 会议论文写作指导。针对 NeurIPS/ICML/ICLR/ACL/AAAI 的投稿要求——摘要结构、Introduction 叙事逻辑、Method 清晰度、实验设置完整性、消融实验设计和审稿人争议点预判",
    "modal": "无服务器 GPU 云平台。使用 Python 装饰器将函数声明为云端可调用，自动处理依赖打包、GPU 资源分配和冷启动优化，支持 Cron 定时任务、Webhook 端点和持久化存储卷",
    "molecular-dynamics": "分子动力学模拟全流程。从 PDB 结构预处理、力场参数分配、溶剂化与离子平衡、能量最小化、NVT/NPT 系综平衡到生产模拟和轨迹分析（RMSD/RMSF/氢键/自由能景观），支持 GROMACS/OpenMM/AMBER 引擎",
    "molfeat": "分子特征化统一接口。一行代码切换 100+ 分子表征方法——ECFP/MACCS 指纹、预训练嵌入、3D 构象特征和量子化学描述符，自动缓存计算结果并标准化为 NumPy/DGL/PyG 格式",
    "nature-data": "Nature 期刊数据可用性声明生成。将手稿中的数据来源、生成方法和访问路径整理为标准化的 Data Availability 章节，区分公开/受限/第三方数据类别并附永久标识符",
    "nature-polishing": "Nature 期刊语言精修。在句子结构（复杂句拆分/被动转主动/冗余删减）和段落逻辑（主题推进/过渡衔接/重点突出）两个层面逐句精修，附修改追踪和修改理由说明",
    "nature-response": "Nature 审稿回复策略。将编辑决定信和审稿意见解析为结构化待办清单，逐条分析审稿人核心关切，起草论点充分且语气专业的逐条回复，规划补充实验和修改优先级",
    "nature-writing": "Nature 风格手稿创作。从空白页面开始，按 IMRAD 结构分步构建引言-方法-结果-讨论，确保每段的叙事弧线、数据描述精确性和科研声明的审慎措辞符合 Nature 期刊风格",
    "networkx": "复杂网络分析 Python 库。构建有向/无向/加权图，计算度分布/聚类系数/最短路径/中心性指标，执行社区检测、图同构测试和网络随机化，支持 10 万节点级图的高效遍历",
    "neurokit2": "生理信号处理工具箱。涵盖 ECG（QRS 检测/HRV 分析）、EDA（皮肤电导分解）、EMG（肌电包络检测）、EOG（眼电伪迹去除）和 PPG（脉搏波特征提取）的全流程处理与分析函数",
    "neuropixels-analysis": "Neuropixels 高密度探针数据分析。加载 SpikeGLX/Open Ephys 记录的 384/960 通道电生理数据，执行自动峰值分类、单位质量评估、LFP 频谱分析和跨脑区同步可视化",
    "nextflow": "可复现生物信息学工作流语言。以 DSL2 语法定义模块化分析流程，自动并行化和容器化执行，内建 AWS/Azure/GCP/HPC 调度器适配，支持 conda/docker/singularity 环境封装",
    "obsidian-kb-artifacts": "Obsidian 知识库结构化产出生成。自动生成文献笔记模板、概念图谱 MOC 页面、项目 Dashboard、标签索引页和双向链接骨架，持续丰富 Obsidian vault 的信息架构",
    "obsidian-literature-workflow": "Obsidian 学术文献管理工作流。从 Zotero 导入论文元数据自动创建结构化笔记——研究问题/方法/结果/局限性/后续方向，通过双向链接连接相关论文和概念形成个人学术知识网络",
    "obsidian-project-kb-core": "Obsidian 项目知识库核心体系。建立 PARA 方法（Projects/Areas/Resources/Archives）的项目知识管理框架，提供项目仪表盘模板、进展日志格式和跨项目知识链接策略",
    "obsidian-source-ingestion": "Obsidian 外部源内容管道。自动化将网页剪藏、RSS 订阅、PDF 高亮、播客转录等外部信息源转化为 Obsidian 格式笔记，保留原始 URL/时间戳/标签并建立与现有笔记的双向链接",
    "omero-integration": "OMERO 显微镜数据管理平台接入。通过 omero-py 客户端查询和下载多维显微镜影像，管理图像元数据、ROI 标注、分析结果和实验批次的层次化组织",
    "onekgpd": "千人基因组计划群体遗传分析。访问 2504 个个体的全基因组变异数据，执行群体结构分析、选择信号检测、等位基因频率谱分析和连锁不平衡衰减模式估算",
    "open-notebook": "开放科学笔记本实践。采用计算笔记本结合叙述性文档的格式记录研究全流程——假设、方法、原始数据、分析代码、结果和解释，确保研究透明和可复现性",
    "opentrons-integration": "Opentrons 液体处理机器人编程。使用 Python Protocol API 编写移液/稀释/分装/磁珠纯化等实验步骤，优化吸头使用和板布局，进行碰撞检查和协议模拟验证",
    "optimize-for-gpu": "GPU 代码优化专家系统。分析 CUDA/PyTorch/JAX 代码的瓶颈——内存带宽/计算利用率/线程束发散/共享内存冲突，提供具体优化方案：内核融合、共享内存平铺、异步拷贝和算子选择",
    "pacsomatic": "PacBio 长读长测序体细胞变异检测。从 HiFi/CLR reads 比对出发，利用深度学习模型区分生殖系变异和体细胞突变，输出 VCF 格式的变异列表和变异等位基因频率估计",
    "paper-lookup": "学术论文快速检索。通过 DOI/PMID/arXiv ID/标题 精准定位论文，返回完整著录信息、摘要、引用计数、PDF 链接和关联数据集，支持批量查询和 BibTeX 格式输出",
    "paper-self-review": "论文投稿前自审框架。按期刊审稿标准逐项检查—摘要完整性、引言叙事、方法可复现性、结果呈现、讨论深度、图表质量、参考文献覆盖面和伦理声明，生成改进优先级列表",
    "paperzilla": "大规模文献管理聚合器。批量搜索多个数据库、自动去重合并、按主题智能聚类和排序，生成可交互的文献图谱和阅读优先级队列",
    "parallel-web": "并行 Web 信息采集框架。异步并发向多个搜索引擎和网站发出请求，收集、解析和结构化为统一格式，内置请求速率控制、反爬规避和结果去重",
    "pathml": "计算病理学工具包。从 WSI 图像的预处理（组织检测/染色归一化/分块）到细胞核分割、组织类型分类和空间特征提取，以及构建端到端多实例学习模型的完整流水线",
    "pathway-enrichment": "通路富集分析。基于超几何检验/GSEA/相机等方法判断差异基因/蛋白/代谢物集在哪些 KEGG/Reactome/WikiPathways/GO 通路中显著富集，输出可可视化的富集棒棒糖图和网络图",
    "pdf": "PDF 文档全面处理指南。pypdf 文本提取与元数据读写、pdfplumber 表格精确解析、reportlab 编程式 PDF 生成、OCR 扫描件文字识别和表单域自动填充",
    "peer-review": "科学手稿同行评审系统方法。从整体评估（新颖性/重要性/方法学严谨性）到逐节审读（摘要/引言/方法/结果/讨论），撰写建设性审稿意见，标注致命缺陷、可修正问题和改进建议",
    "pennylane": "量子机器学习库。将量子电路视为可微分的计算图进行自动微分和梯度优化，实现变分量子算法、量子神经网络和混合经典-量子模型，支持 IBM/PyQuil/Azure 等多后端量子硬件",
    "phylogenetics": "系统发育分析全流程。从多序列比对调参到模型选择，推断最大似然/贝叶斯/距离法的系统发育树，执行自展检验评估分支支持度，并在树上标注祖先状态和分子钟假设检验",
    "pi-agent": "Pi 终端编码助手扩展。在 Pi 环境中操作文件、执行命令、管理依赖和提交代码的完整工作流，支持多步骤任务的上下文保持和断点恢复",
    "planning-with-files": "基于文件系统的任务规划方法论。使用 Markdown 文件作为持久化状态存储，通过 checklists、notes 和 progress logs 追踪多步骤任务的状态和决策，兼容 git 版本控制",
    "plugin-creator": "Codex 插件创建脚手架。生成标准目录结构、配置文件模板和示例代码，自动校验插件合规性，提供本地测试和发布到市场的完整部署流水线",
    "plugin-structure": "Codex 插件架构标准。定义插件的目录结构、配置格式、依赖声明、版本兼容性矩阵和安全权限模型，提供清单式验证检查项和设计模式参考",
    "polars": "极速 DataFrame 引擎。基于 Apache Arrow 列式存储的零拷贝操作，实现懒执行查询优化器和多线程并行，10-100 倍于 pandas 的处理速度，原生支持流式数据、时间序列和分组聚合",
    "polars-bio": "基因组区间操作加速库。利用 Polars 的列式引擎对 BED/GFF/VCF/BigWig 文件执行亚秒级的区间重叠/合并/最近邻查询和基因组特征统计，支持流式处理超大基因组注释文件",
    "post-acceptance": "论文接收后检查清单。从相机就绪修改、版权转让、补充材料准备到会议演讲排练、海报打印和差旅安排的完整时间线管理工具",
    "pptx": "PowerPoint 演示文稿编程操作。python-pptx 创建和编辑幻灯片，添加文本框/图表/表格/图片/形状，应用母版和自定义布局，设置动画和切换效果",
    "pptx-posters": "PowerPoint 学术海报制作。将幻灯片尺寸设为 A0/A1 标准，利用网格对齐和参考线布局多栏内容，嵌入高分辨率图片和图表，导出印刷级 PDF",
    "primekg": "精准医学知识图谱查询。遍历 20+ 数据库整合的疾病-基因-药物-表型-副作用关系网络，支持基于图嵌入的药物重定向预测、患者-疾病关联推理和多跳知识发现",
    "protocolsio-integration": "protocols.io 实验方案平台集成。创建/发布/协作编辑分步骤实验方案，嵌入试剂/设备/时间参数，导出为 PDF/Word，与 Benchling/LabArchives 等工具联动",
    "publication-chart-skill": "发表级图表制作端到端工作流。从原始数据到最终输出的完整链路——选择合适的图表类型、精细化调整配色和标注、设置符合期刊模板的尺寸和分辨率，输出 TIFF/PDF/EPS",
    "pufferlib": "强化学习环境并行化加速库。将 Gym/Gymnasium 环境向量化并分配到多进程，实现异步采样和策略更新的流水线执行，数倍提升 PPO/SAC 等算法的训练吞吐",
    "pydeseq2": "DESeq2 的 Python 原生实现。完整的差异表达分析流程——尺寸因子估计、负二项分布拟合、Wald 检验/LRT 检验、多重检验校正和结果可视化（MA 图/火山图/热图）",
    "pydicom": "DICOM 医学影像数据处理。读取 DICOM 文件中的像素数据和元数据标签，执行格式转换、匿名化处理、模态 LUT 应用和窗宽窗位调整，兼容 CT/MRI/XA/US/PT 等模态",
    "pyhealth": "临床深度学习工具包。统一的 EHR 数据处理流水线——从 MIMIC/eICU 原始表格到患者时间线构建、ICD 编码映射、缺失值填补，提供诊断预测、再入院预测和药物推荐的基准模型",
    "pylabrobot": "实验室自动化统一控制框架。抽象各种液体处理平台为统一驱动接口，编写一次实验流程即可在不同品牌机器人上执行，支持 Hamilton/Tecan/Opentrons 等主流设备",
    "pymatgen": "Materials Project 核心计算库。晶体结构构建与对称性分析、相图计算、电子结构解析、缺陷形成能计算和电池材料性质预测，直接与 VASP/Quantum ESPRESSO 等 DFT 代码对接",
    "pymc": "概率编程与贝叶斯建模。使用直观的 Python 语法定义概率模型，自动推导后验分布（MCMC/NUTS/ADVI），进行后验预测检查和模型比较（WAIC/LOO），输出可发表的统计推断结论",
    "pymoo": "多目标优化算法框架。实现 NSGA-II/NSGA-III/MOEAD/CTAEA 等进化算法，支持约束处理、多标准决策、超参数调优和帕累托前沿可视化，适用于工程设计和参数搜索场景",
    "pyopenms": "OpenMS 质谱数据分析 Python 接口。峰检测、保留时间对齐、特征链接、同位素模式评分和蛋白质鉴定搜索，暴露 3000+ OpenMS C++ 类的完整 Python 绑定",
    "pysam": "高通量测序数据格式读写库。高效的 SAM/BAM/CRAM 文件随机访问和区间查询、VCF/BCF 变异记录的遍历和过滤、FASTA/FASTQ 序列索引读取，封装 htslib C 库的全部功能",
    "pytdc": "药物发现 AI 基准平台。统一访问 ADMET/药物-靶标相互作用/分子生成/逆合成/药物重定向等 50+ 基准数据集，提供标准化的数据分割和评估协议，支持 30+ 预训练分子模型即插即用评估",
    "pytorch-lightning": "PyTorch 工程标准化框架。将训练循环、验证逻辑、优化器调度和分布式策略封装为可复用的 LightningModule，自动处理混合精度、梯度累积、多 GPU 和 TPU 训练细节",
    "pyzotero": "Zotero API Python 客户端。程序化管理 Zotero 文献库——增删改查条目、批量导入导出、附件上传下载、标签和集合操作，支持个人库和群组库的双向同步",
    "qiskit": "IBM 量子计算全栈框架。从量子电路的可视化构建到在真实 IBM 量子处理器上执行，提供 Transpiler 电路优化器、错误缓解协议、动态电路和量子经典混合算法（QAOA/VQE）",
    "qutip": "量子光学与开放量子系统模拟。Lindblad 主方程求解、蒙特卡洛波函数演化、稳态求解器、关联函数计算和 Wigner 函数可视化，适用于腔 QED/量子点/离子阱等物理系统",
    "rdkit": "化学信息学工业标准库。分子指纹生成、子结构搜索、化学反应处理、药效团识别、构象生成与对齐、物理化学性质计算和最大公共子结构检测",
    "research-grants": "科研基金申请书撰写。针对 NSF/NIH/ERC/NSFC 的格式要求，生成项目摘要、研究目标与意义、文献综述、初步数据和可行性分析、研究方法、预算编制和时间表的完整申请框架",
    "research-ideation": "科研项目启动全流程。将模糊的研究兴趣转化为结构化的研究问题，进行系统文献检索和空白分析，形成可检验的假设，设计逐步展开的实验方案并建立可追溯的研究合约",
    "research-lookup": "跨源学术信息聚合检索。同时检索 PubMed/Semantic Scholar/OpenAlex/Europe PMC/Dimensions，合并去重并按相关度或时间排序，输出统一格式的文献列表和支持材料",
    "results-analysis": "ML/AI 实验结果严格分析框架。确保实验对比的公平性——控制随机种子、固定数据分割、记录超参数和运行环境，执行统计显著性检验和效应量计算，输出证据分级结论",
    "results-report": "实验完成后的综合总结报告生成。按问题-方法-结果-讨论结构整合实验输出和分析产物，自动从日志和检查点提取关键指标，生成包含表格和图表的完整报告",
    "review-response": "审稿意见系统化回复流程。将每条审稿意见编号分类，起草逐条回复——明确说明已做修改、逐项回应关切、合理反驳不当意见并附证据，最后生成修改对照表和回复信整合版",
    "rowan": "三维旋转四元数数学库。使用四元数进行无万向节锁的 3D 旋转操作，支持与欧拉角/旋转矩阵/轴角的互转，适用于分子构象采样和空间变换计算",
    "scanpy": "单细胞分析旗舰工具包。从原始 UMI 计数矩阵出发——质控过滤、标准化、高变基因选择、PCA 降维、UMAP/t-SNE 可视化、Leiden/Louvain 聚类、差异表达和细胞类型标注的完整标准流程",
    "scholar-evaluation": "ScholarEval 学术工作系统化评估。按新颖性、方法严谨性、结果可靠性、讨论深度、写作质量和潜在影响力六个维度逐项评分，提供评分依据和具体改进建议",
    "scientific-brainstorming": "结构化科学头脑风暴。使用 SCAMPER/TRIZ/类比推理等方法引导发散思维，然后通过可行性/新颖性/重要性矩阵筛选和优先级排序，输出可执行的研究概念卡片",
    "scientific-critical-thinking": "科学批判性思维训练。对研究声明进行逐层质疑——假设是否符合已知理论、方法是否充分控制混淆因素、结论是否在数据支持范围内，培养识别逻辑谬误和认知偏差的能力",
    "scientific-schematics": "出版级科学示意图绘制。使用 matplotlib/inkscape/tikz 等工具创建美观清晰的机制示意图、信号通路图、实验流程图和概念图，遵循配色/线条粗细/字体一致性的图形设计原则",
    "scientific-slides": "学术演讲幻灯片设计。从单一消息驱动的叙事结构出发，控制每张幻灯片的信息密度、图表可读性和可视化层次，确保 10 排后排观众也能清晰阅读所有内容",
    "scientific-visualization": "科学数据可视化最佳实践。基于数据类型的图表选择决策树、色彩映射的感知均匀性选择、误差线和统计注释的规范标注以及多面板图的对齐与布局原则",
    "scientific-writing": "AI 驱动的深度科研写作核心。融合自动文献检索、论点组织和科学写作规范——从引言叙事弧到方法清晰度、结果客观呈现和讨论部分的见解深度，输出符合期刊标准的完整手稿",
    "scikit-bio": "生物学数据处理综合库。提供多序列比对算法、分子距离矩阵计算、系统发育树的构建与统计检验、多样性指数计算和生态群落分析，支持 scikit-learn 兼容 API",
    "scikit-learn": "经典机器学习全栈库。涵盖数据预处理流水线、监督学习、无监督学习、模型选择、交叉验证和超参数优化，超过 50 个内置数据集和 200+ 算法实现",
    "scikit-survival": "生存分析机器学习扩展。实现 Cox 比例风险模型、随机生存森林、梯度提升生存模型和竞争风险模型，提供时间依赖 AUC 和 Brier Score 等生存模型专用评估指标",
    "scvelo": "RNA 速度分析工具。从 spliced/unspliced 计数比推断每个细胞的转录动态方向和速度，揭示分化和发育过程中的细胞命运决策、谱系轨迹和潜在驱动基因",
    "scvi-tools": "单细胞变分推断建模框架。使用深度生成模型对单细胞数据进行批效应校正、缺失值填补、差异表达和细胞类型解卷积，内置 scVI/scANVI/总VI 等 10+ 预训练模型",
    "seaborn": "统计数据可视化美学层。在 matplotlib 之上提供美观默认主题和调色板，专为统计图表设计——分类散点/箱线/小提琴/热图/回归拟合图/分布图——一函数即出图",
    "shap": "模型预测解释工具。计算 SHAP 值量化每个特征对单个预测的贡献方向和大小，提供全局特征重要性条形图、单样本瀑布图和依赖图等多种可视化方式解释黑盒模型",
    "simpy": "离散事件仿真框架。用生成器语法定义进程和资源交互——排队系统、生产线、供应链、医院流程——自动推进仿真时钟和事件调度，输出等待时间/资源利用率/吞吐量等统计指标",
    "skill-creator": "Codex Skill 创建完整工作流。从概念设计、脚手架生成、SKILL.md 编写规范、references 组织到测试验证和发布上线，提供清单式和示例驱动的开发指南",
    "skill-development": "Skill 开发最佳实践指南。定义 Skill 的粒度选择、触发条件下的精确匹配策略、输出格式的标准化、与其他 Skill 的编排模式和渐进式复杂度管理",
    "skill-improver": "Skill 质量改进框架。分析已有 Skill 的触发准确率、输出质量和用户反馈，诊断模糊描述/范围过宽/缺少示例等问题并提供针对性优化方案",
    "skill-installer": "Skill 一键安装工具。通过 GitHub URL 自动下载、解压、验证并安装 Skill 到正确的 .codex/skills 目录，自动处理依赖冲突和版本兼容性检查",
    "skill-manager": "Skill 目录管理工具。扫描所有 Skill 目录自动检测新增，按类别分组生成可读的中文 Markdown 字典，支持订阅/隐藏操作，输出文件到桌面便于随时查阅",
    "skill-quality-reviewer": "Skill 质量评审检查单。按完整性/可用性/规范性三个维度逐项评分——触发描述是否明确、工作流是否完整、参考资料是否充分、输出格式是否规范、错误处理是否完善",
    "stable-baselines3": "强化学习算法标准实现。提供 PPO/A2C/DQN/SAC/TD3 等算法的即用实现，统一的 train/predict/save/load 接口，支持自定义网络架构、回调函数和超参数调优集成",
    "statistical-analysis": "统计分析方法论全集。从描述性统计到推断性检验——t 检验/ANOVA/卡方/非参数检验/回归分析/生存分析/多元分析，针对每种方法提供适用条件、假设检验和结果解读的完整决策树",
    "statistical-power": "统计功效与样本量计算。计算检测特定效应量所需的最小样本量、在给定样本量下的可检测效应量和研究可达的统计功效，支持 t 检验/ANOVA/比例/回归/生存分析等场景",
    "statsmodels": "统计计量经济学建模库。OLS/WLS/GLS/逻辑回归/泊松回归/时间序列 ARIMA/状态空间模型/面板数据模型/多重插补和多重检验校正，输出 R/SAS 风格的详尽回归摘要表",
    "sympy": "符号数学计算引擎。解析求导/积分/极限/级数展开/微分方程解析解/矩阵符号运算/方程求解，输出可渲染的 LaTeX 数学公式，将符号表达式转换为可执行的 NumPy 函数",
    "tamarind": "蛋白质嵌入大规模计算与下游分析。批量运行 ESM/ProtBERT 等蛋白语言模型生成序列嵌入，进行嵌入空间的聚类/检索/迁移学习和功能位点预测",
    "tiledbvcf": "基因组变异数据的高效存储。将大规模 VCF/BCF 文件转为 TileDB 格式，实现按基因组区域/样本子集的亚秒级随机查询，支持 Spark/Dask 分布式处理海量人群变异数据",
    "timesfm-forecasting": "Google 时间序列基础模型。在无需重新训练的条件下对任意频率的时间序列进行 zero-shot 预测，支持点预测和概率预测，自动处理趋势、季节性和节假日效应",
    "torch-geometric": "PyTorch 图神经网络扩展。提供 GCN/GAT/GIN/GraphSAGE 等 40+ 图卷积层、mini-batch 图采样器、大规模图训练策略和 100+ 基准数据集，覆盖节点分类/链接预测/图分类任务",
    "torchdrug": "基于 PyTorch 的药物发现工具箱。实现图神经网络用于分子性质预测、知识图谱推理用于药物-靶标关联、分子生成用于从头药物设计和逆合成路径规划",
    "transformers": "Hugging Face 预训练模型统一接口。通过 AutoModel/AutoTokenizer API 加载 20 万+ 预训练模型，覆盖 NLP/CV/语音/多模态领域，支持训练/推理/量化/ONNX 导出和模型压缩",
    "treatment-plans": "治疗方案结构化撰写。按慢性病/围手术期/康复/心理健康/疼痛管理等场景的分类模板，系统地记录诊断依据、治疗目标、分阶段干预措施、评估指标和随访计划",
    "ui-ux-pro-max": "UI/UX 设计需求到实现转化。将自然语言 UI 描述解析为设计规范——组件层级/交互状态/间距尺度/响应式断点，输出可直接实现的技术规格和前端代码框架",
    "umap-learn": "高维数据可视化降维。UMAP 算法在保持数据结构方面优于 t-SNE，同时速度快一个数量级，支持监督降维、增量学习和与 sklearn 兼容的 API",
    "usfiscaldata": "美国财政部公开财政数据。通过 REST API 访问国债余额、利率、拍卖结果、TARP 数据和州政府财政统计的时间序列，无需注册即可获取结构化 JSON 数据",
    "uv-package-manager": "Rust 编写的极速 Python 包管理工具。安装速度比 pip 快 10-100 倍，内置虚拟环境管理和确定性依赖锁定，完全兼容 pip/poetry/pip-tools 的依赖声明格式",
    "vaex": "十亿级数据懒计算 DataFrame。以内存映射方式读取 HDF5/Apache Arrow/Parquet/CSV 格式的 TB 级数据，用虚拟列延迟计算统计量和可视化，不消耗内存即可交互式探索大数据集",
    "venue-templates": "学术投稿模板与指南。涵盖 Nature/Science/Cell/ACS/RSC/IEEE/Springer 等主流期刊的 LaTeX 模板和 Word 模板，以及 NeurIPS/ICML/CVPR/ACL/AAAI/SIGGRAPH 等顶级会议的投稿格式规范",
    "verification-loop": "代码变更自动验证闭环。分析改动范围自动生成测试检查项，执行后比对预期与实际输出，生成带截图/日志对比的验证报告，标注通过/失败/需人工确认项",
    "web-design-reviewer": "网页设计质量自动审查。通过 Playwright 截图进行视觉回归检测——布局错位/颜色对比度不足/字体渲染异常/响应式断点断裂，输出问题截图和 CSS 修复建议",
    "webapp-testing": "Web 应用 Playwright 自动化测试。使用原生 Python 的 Playwright 脚本进行端到端测试——页面导航、元素交互、断言验证、截图对比和网络请求监控，支持 Chromium/Firefox/WebKit",
    "what-if-oracle": "多分支情景分析决策支持。构建事件树探索未来可能路径，每分支独立评估概率/影响/早期信号，进行反事实推理和敏感性分析，识别稳健策略和关键风险节点",
    "writing-anti-ai": "AI 写作痕迹消除。识别和去除 AI 生成文本的典型模式——过度结构化的段落/重复句式/空洞过渡词/缺乏个人声音，将其转化为流畅自然的人类写作文本，支持中英双语",
    "xlsx": "Excel 电子表格编程操作。openpyxl 全面控制——单元格样式/条件格式/数据验证/公式/图表/数据透视表/命名区域，兼容 .xlsx/.xlsm 格式读写和模板填充",
    "zarr-python": "多维数组分块压缩存储。对远超内存的 N 维数组进行分块压缩存储，支持并行读写/维度切片/增量追加和云对象存储直接访问，广泛应用于卫星影像/显微数据/气候模拟",
    "zotero-mcp-code": "Zotero 代码执行文献检索集成。通过 MCP 协议在代码环境内直接查询 Zotero 文献库，利用编程逻辑进行复杂筛选、批量处理和与其他数据源交叉比对",
    "zotero-code-execution-main": "Zotero 代码执行文献检索集成。通过 MCP 协议在代码环境内直接查询 Zotero 文献库，利用编程逻辑进行复杂筛选、批量处理和与其他数据源交叉比对",
    "zotero-obsidian-bridge": "Zotero-Obsidian 双向同步桥。自动将 Zotero 中的文献条目和 PDF 批注转为 Obsidian 结构化笔记，并同步回笔记中的引用信息更新到 Zotero，保持两个工具的文献状态完全一致",
    "imagegen": "Codex 内置 AI 图像生成工具。直接从对话中请求生成或编辑项目所需的图片——网站素材、游戏资产、UI 模型、产品展示和社交媒体配图，自动选择合适模型和参数",
    "openai-docs": "OpenAI 官方文档实时查询。通过 MCP 服务器访问最新的 OpenAI 开发者文档，获取模型列表、API 参数、定价、速率限制和升级指南等权威信息",
}
def generate_markdown(registry, new_only=False, subscribed_only=False):
    lines = []
    lines.append("# Skill 字典")
    lines.append(f"> 自动管理的 Skill 目录。最后更新：{time.strftime('%Y-%m-%d %H:%M')}")
    lines.append("")
    total = len(registry)
    subscribed = sum(1 for v in registry.values() if v.get("status") == "subscribed")
    unsubscribed = sum(1 for v in registry.values() if v.get("status") == "unsubscribed")
    new_count = sum(1 for v in registry.values() if v.get("status") == "new")
    removed = sum(1 for v in registry.values() if v.get("status") == "removed")
    lines.append(f"- **总计**：{total} | **已订阅**：{subscribed} | **已隐藏**：{unsubscribed} | **新发现**：{new_count} | **已移除**：{removed}")
    lines.append("")

    # --- Table of Contents ---
    # First pass: collect categories that will appear in main section
    toc_cats = set()
    for name, info in registry.items():
        st = info.get("status", "?")
        if new_only and st != "new":
            continue
        if subscribed_only and st != "subscribed":
            continue
        if st in ("subscribed", "new") or (not new_only and not subscribed_only):
            cat = guess_category(name, info.get("desc", ""))
            toc_cats.add(cat)
    if toc_cats:
        lines.append("## 目录")
        lines.append("")
        n = 1
        for cat in sorted(toc_cats):
            count = sum(1 for name, info in registry.items()
                       if guess_category(name, info.get("desc", "")) == cat
                       and info.get("status") not in ("unsubscribed",)
                       and (not new_only or info.get("status") == "new")
                       and (not subscribed_only or info.get("status") == "subscribed"))
            anchor = cat.replace(" ", "-")
            lines.append(f"{n}. [**{cat}**（{count}）](#{anchor})")
            n += 1
        lines.append("")

    main_items = {}
    hidden_items = {}
    for name, info in registry.items():
        st = info.get("status", "?")
        if new_only and st != "new":
            continue
        if subscribed_only and st != "subscribed":
            continue
        cat = guess_category(name, info.get("desc", ""))
        if st in ("subscribed", "new"):
            main_items.setdefault(cat, []).append((name, info))
        elif st == "unsubscribed":
            hidden_items.setdefault(cat, []).append((name, info))
        else:
            main_items.setdefault(cat, []).append((name, info))
    for cat in sorted(main_items.keys()):
        items = sorted(main_items[cat], key=lambda x: x[0].lower())
        heading_level = "##" if (new_only or subscribed_only) else "###"
        anchor = cat.replace(" ", "-")
        lines.append(f"<a id=\"{anchor}\"></a>")
        lines.append(f"{heading_level} {cat}")
        lines.append("")
        lines.append("| Skill | 状态 | 描述 |")
        lines.append("|-------|------|------|")
        for name, info in items:
            st = info.get("status", "?")
            badge = {"subscribed": "已订阅", "new": "新增", "removed": "已移除"}.get(st, "?")
            desc_zh = DESC_ZH.get(info.get("dir", name), "")
            if desc_zh:
                desc = desc_zh
            else:
                desc = (info.get("desc", "") or "")[:120].replace("|", "\\|")
            lines.append(f"| **{name}** | {badge} | {desc} |")
        lines.append("")
    if not new_only and not subscribed_only and hidden_items:
        lines.append("---")
        lines.append("")
        lines.append("## 已隐藏")
        lines.append("")
        lines.append("| Skill | 类别 | 描述 |")
        lines.append("|-------|------|------|")
        all_hidden = []
        for cat, items in hidden_items.items():
            for name, info in items:
                all_hidden.append((name, info, cat))
        all_hidden.sort(key=lambda x: x[0].lower())
        for name, info, cat in all_hidden:
            desc_zh = DESC_ZH.get(info.get("dir", name), "")
            if desc_zh:
                desc = desc_zh
            else:
                desc = (info.get("desc", "") or "")[:100].replace("|", "\\|")
            lines.append(f"| **{name}** | {cat} | {desc} |")
        lines.append("")
    lines.append("---")
    lines.append("### 使用命令")
    lines.append("")
    lines.append("| 命令 | 作用 |")
    lines.append("|------|------|")
    lines.append("| `sync skills` | 扫描所有 Skill 并更新字典 |")
    lines.append("| `show my skills` | 查看完整字典 |")
    lines.append("| `show new skills` | 只看新发现的 Skill |")
    lines.append("| `show subscribed skills` | 只看已订阅的 Skill |")
    lines.append("| `subscribe to X` | 订阅某个 Skill |")
    lines.append("| `unsubscribe X` | 隐藏不需要的 Skill |")
    return "\n".join(lines)

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "sync"
    if action == "sync":
        registry, scanned, new_skills = sync()
        md = generate_markdown(registry)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(md)
        if new_skills:
            print(f"NEW: {len(new_skills)} new skills: " + ", ".join(new_skills))
        else:
            total = len(registry)
            sub = sum(1 for v in registry.values() if v.get("status")=="subscribed")
            hid = sum(1 for v in registry.values() if v.get("status")=="unsubscribed")
            print(f"OK: Total {total}, subscribed {sub}, hidden {hid}")
    elif action == "subscribe":
        name = sys.argv[2]
        registry = load_registry()
        if subscribe(name, registry):
            print(f"OK: Subscribed to '{name}'")
        else:
            print(f"ERR: Skill '{name}' not found")
    elif action == "unsubscribe":
        name = sys.argv[2]
        registry = load_registry()
        if unsubscribe(name, registry):
            print(f"OK: Unsubscribed from '{name}'")
        else:
            print(f"ERR: Skill '{name}' not found")
    elif action == "show":
        registry, scanned, new_skills = sync()
        mode = sys.argv[2] if len(sys.argv) > 2 else "all"
        md = generate_markdown(registry, new_only=(mode=="new"), subscribed_only=(mode=="subscribed"))
        print(md)
    elif action == "markdown":
        registry = load_registry()
        md = generate_markdown(registry)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"OK: Written to {OUTPUT_FILE}")
