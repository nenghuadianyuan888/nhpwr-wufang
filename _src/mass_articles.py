# -*- coding: utf-8 -*-
"""无局放变频电源 — 扩词长尾文章生成器（10000 篇，确定性、可重复构建）。

文章维度：试品（20 类）× 电压等级 × 标准功率段（8 档）× 17 个内容角度。
每篇按电容量、试验电压、频率计算试品容量、试验电流、谐振电感、输入容量等数值，
再结合所选功率段给出“够用/偏紧/不足/选大了”的结论，避免只有模板空话。
生成结果供 build.py 的 build_mass() 渲染到 /articles/<slug>/。
"""
import math
import hashlib

TARGET = 10000
POWERS = [10, 20, 30, 50, 100, 150, 200, 300]
MODEL = {10: "NHJF3-10K", 20: "NHJF3-20K", 30: "NHJF3-30K", 50: "NHJF3-50K",
         100: "NHJF3-100K", 150: "NHJF3-150K", 200: "NHJF3-200K", 300: "NHJF3-300K"}
PSLUG = {10: "nhjf3-10k", 20: "nhjf3-20k", 30: "nhjf3-30k", 50: "nhjf3-50k",
         100: "nhjf3-100k", 150: "nhjf3-150k", 200: "nhjf3-200k", 300: "nhjf3-300k"}

# name, key, volts, cap_pF@10kV, cap exponent, test freq Hz, solution slug, tech slugs
SPECIMENS = [
 ("配电变压器", "distribution-transformer", [10, 35], 3000, 0.35, 150, "transformer", ["transformer-factory-test-bench-config", "dry-transformer-induced-test"]),
 ("干式变压器", "dry-transformer", [10, 35, 66, 110], 2500, 0.35, 150, "transformer", ["dry-transformer-induced-test", "pd-free-vfd-transformer-test"]),
 ("油浸式电力变压器", "oil-immersed-transformer", [35, 66, 110, 220], 4000, 0.35, 150, "transformer", ["oiltank-transformer-inducted-test-guide", "transformer-pd-measurement"]),
 ("大型电力变压器", "large-power-transformer", [110, 220, 330, 500], 6000, 0.35, 150, "transformer", ["gb1094-3-pd-test-supply", "transformer-factory-test-bench-config"]),
 ("电压互感器", "voltage-transformer", [10, 35, 66, 110, 220], 800, 0.30, 150, "instrument-transformer", ["instrument-transformer-power", "pd-free-vfd-instrument-transformer-test"]),
 ("电流互感器", "current-transformer", [10, 35, 66, 110, 220], 500, 0.30, 150, "instrument-transformer", ["instrument-transformer-power", "instrument-transformer-factory-test"]),
 ("组合互感器", "combined-transformer", [10, 35, 66, 110], 900, 0.30, 150, "instrument-transformer", ["instrument-transformer-factory-test", "pd-free-vfd-instrument-transformer-test"]),
 ("电力电缆", "power-cable", [10, 35, 66, 110, 220], 30000, 0.35, 30, "cable", ["cable-short-length-resonance", "pd-free-vfd-cable-test"]),
 ("交联电缆", "xlpe-cable", [10, 35, 66, 110, 220], 40000, 0.35, 30, "cable", ["cable-test-frequency", "cable-short-length-resonance"]),
 ("电缆附件", "cable-accessory", [10, 35, 66, 110, 220], 8000, 0.30, 30, "cable", ["cable-test-frequency", "pd-free-vfd-cable-test"]),
 ("GIS组合电器", "gis-switchgear", [66, 110, 220, 330, 500], 150, 0.35, 100, "gis", ["gis-test-power", "pd-free-vfd-gis-test"]),
 ("开关柜", "switchgear-cabinet", [10, 35], 120, 0.35, 100, "switchgear", ["switchgear-ac-withstand-test", "vfd-application-switchgear"]),
 ("环网柜", "ring-main-unit", [10, 35], 80, 0.35, 100, "switchgear", ["switchgear-ac-withstand-test", "vfd-application-switchgear"]),
 ("发电机", "generator", [10, 35], 150000, 0.30, 150, "generator", ["generator-ac-withstand-test", "vfd-application-lab"]),
 ("调相机", "synchronous-condenser", [10, 35], 200000, 0.30, 150, "generator", ["generator-ac-withstand-test", "vfd-application-lab"]),
 ("并联电抗器", "shunt-reactor", [35, 66, 110, 220, 330, 500], 2000, 0.35, 150, "transformer", ["reactor-inducted-withstand", "transformer-factory-test-bench-config"]),
 ("消弧线圈", "arc-suppression-coil", [10, 35, 66], 1200, 0.35, 150, "transformer", ["reactor-inducted-withstand", "transformer-factory-test-bench-config"]),
 ("接地变压器", "grounding-transformer", [10, 35], 3000, 0.30, 150, "transformer", ["transformer-factory-test-bench-config", "transformer-pd-measurement"]),
 ("套管", "bushing", [35, 66, 110, 220, 500], 300, 0.35, 150, "transformer", ["transformer-pd-measurement", "pd-background-high"]),
 ("绝缘子", "insulator", [10, 35, 110, 220, 500], 50, 0.35, 150, "transformer", ["pd-background-high", "switchgear-ac-withstand-test"]),
]

# 17 个内容角度：key、分类名、标题模板、mode(用直接容量还是谐振容量判定)、导语
ANGLES = [
 {"key": "selection", "cat": "选型指南", "mode": "direct",
  "title": "{v}kV{sp}用{p}kW无局放变频电源选型指南",
  "lead": ["{v}kV {sp}的试验电压、电容量和试验频率共同决定电源容量。选型时先把试品折算成视在功率，再按 1.2–1.3 倍余量匹配标准功率段，不能只看试品名称。",
           "对 {p}kW（{model}）而言，关键不是“能不能开机”，而是能否在目标局放下连续稳定输出；同时要核对输入容量、输出电压范围和配套励磁变压器。"]},
 {"key": "capacity", "cat": "容量计算", "mode": "direct",
  "title": "{v}kV{sp}试验容量计算与{p}kW无局放变频电源核算",
  "lead": ["容量核算的基本式是 S=2πfCU²。C 取试品电容量，U 取试验电压，f 取试验频率；单位统一为 μF、kV、Hz 时，S 的单位是 kVA。",
           "核算结果要与电源额定容量、励磁变压器容量和电抗器电流一起看；只按有功功率估算会低估无功需求，升压阶段容易过流。"]},
 {"key": "induced", "cat": "试验方案", "mode": "direct",
  "title": "{v}kV{sp}感应耐压试验用{p}kW无局放变频电源方案",
  "lead": ["{v}kV {sp}的感应耐压通常在 100–200Hz 倍频下进行，以避免铁芯饱和并缩短试验时间；电源需在目标频率下提供稳定正弦电压和足够容量。",
           "试验前先测背景局放，按升压、保持、降压的流程执行；{p}kW 主机应配置外置滤波器、励磁变压器和电容分压器。"]},
 {"key": "pd", "cat": "局放试验", "mode": "direct",
  "title": "{v}kV{sp}局部放电试验：{p}kW无局放变频电源配置",
  "lead": ["局部放电读数以 pC 计，回路中任何悬浮导体、接地不良或高频干扰都会抬高背景。电源侧局放 ≤10pC 只是起点，现场还要做单点接地和屏蔽布线。",
           "对 {v}kV {sp}，按 q–U 曲线记录起始电压、规定测量电压下的 pC 值和熄灭电压；{p}kW 电源应提前空载升压确认背景。"]},
 {"key": "wiring", "cat": "试验接线", "mode": "direct",
  "title": "{v}kV{sp}试验接线：{p}kW无局放变频电源+励磁变+分压器",
  "lead": ["典型接线为：{p}kW 变频电源输出→外置无局放滤波器→无局放励磁变压器→试品；电容分压器与耦合电容器并在试品高压端，局放仪与检测阻抗单点接地。",
           "接线时先接保护地，再接通主回路；试品外壳、铁芯、低压端按试验方案接地，高压引线短而平滑，避免尖端和交叉。"]},
 {"key": "price", "cat": "价格报价", "mode": "direct",
  "title": "{v}kV{sp}用{p}kW无局放变频电源价格与报价构成",
  "lead": ["{v}kV {sp}用 {p}kW 无局放变频电源的价格由主机容量、频率范围、局放等级、配套设备与交付条件共同决定，不存在统一挂牌价。",
           "询价时把试品电容量、试验电压、目标局放、是否要励磁变/电抗器/分压器/局放仪写清，厂家才能给出可比的整套报价。"]},
 {"key": "manufacturer", "cat": "厂家选择", "mode": "direct",
  "title": "{v}kV{sp}无局放变频电源（{p}kW）厂家选择清单",
  "lead": ["选择 {v}kV {sp} 用 {p}kW 无局放变频电源的厂家，要看其是否具备局放测量环境、隔离变压器与滤波器工艺、同功率段出厂记录和现场调试能力。",
           "除主机外，还要确认能否成套提供无局放励磁变压器、电抗器、分压器和局放仪，避免多供应商联调时责任不清。"]},
 {"key": "trouble", "cat": "故障排查", "mode": "direct",
  "title": "{v}kV{sp}试验中{p}kW无局放变频电源过流与报警排查",
  "lead": ["{v}kV {sp}试验中 {p}kW 电源报过流，常见原因包括试品击穿、励磁涌流、谐振点偏离、输出短路或接线错误；先看报警代码再分段排查。",
           "保护动作后不要反复强启：切断输出、放电接地，检查试品绝缘与接线，再空载升压确认电源本身正常。"]},
 {"key": "resonance", "cat": "串联谐振", "mode": "res",
  "title": "{v}kV{sp}串联谐振：{p}kW无局放变频电源与电抗器配置",
  "lead": ["串联谐振通过电抗器与试品电容在试验频率谐振，使电源只提供回路损耗。对 {v}kV {sp}，若直接带载容量不足，应优先考虑谐振方案。",
           "谐振频率 f=1/(2π√(LC))，电源需在 20–300Hz 或更宽范围内扫频；电抗器额定电流和电压按试品电流与 Q 倍电压校核。"]},
 {"key": "compare", "cat": "方案对比", "mode": "direct",
  "title": "{v}kV{sp}试验：{p}kW无局放变频电源与传统试验变压器对比",
  "lead": ["传统工频试验变压器结构简单、成本低，但频率固定、容量随试品增大；无局放变频电源频率可调、局放低，可做倍频感应耐压与串联谐振。",
           "对 {v}kV {sp}，若需要做局放、倍频或谐振，{p}kW 变频电源方案更合适；若只是小容量 50Hz 工频耐压，可比较两种方案的全周期成本。"]},
 {"key": "frequency", "cat": "频率选择", "mode": "direct",
  "title": "{v}kV{sp}试验频率选择与{p}kW无局放变频电源45–500Hz/20–300Hz",
  "lead": ["45–500Hz 适用于变压器、互感器倍频感应耐压和 GIS 试验；20–300Hz 更适合电缆谐振与低频试验。频率范围不同，价格和配套电抗器也不同。",
           "{v}kV {sp}的具体试验频率应按标准、试品铁芯和电抗器参数确定；{p}kW 电源应支持 0.1Hz 步进并与电抗器电感范围匹配。"]},
 {"key": "cable", "cat": "输出回路", "mode": "direct",
  "title": "{v}kV{sp}试验：{p}kW无局放变频电源输出电缆与励磁变距离",
  "lead": ["电源到励磁变压器、滤波器和试品的距离会影响压降与高频干扰。{v}kV {sp}试验应缩短输出电缆，外置滤波器尽量靠近励磁变压器低压侧。",
           "输出电缆按额定电流和压降选截面，输入输出分槽走线；电缆过长或盘圈会加剧载波耦合，必要时把滤波器移到试品附近。"]},
 {"key": "protection", "cat": "保护联锁", "mode": "direct",
  "title": "{v}kV{sp}试验用{p}kW无局放变频电源保护与安全联锁",
  "lead": ["{p}kW 无局放变频电源的保护通常包括输入缺相/欠压、母线过压、逆变过流、输出短路、过热以及急停/门锁联锁；水冷机型还有流量和水温保护。",
           "保护参数应与试品和励磁变压器匹配，试品击穿时快速封锁输出；不要为“能升压”而短接保护或提高过流阈值。"]},
 {"key": "maintenance", "cat": "维护年检", "mode": "direct",
  "title": "{v}kV{sp}工位{p}kW无局放变频电源维护与年检",
  "lead": ["日常巡检看风机/水泵、滤网、端子温升和触摸屏报警；季度清理灰尘、紧固端子、检查绝缘件；年度测绝缘、做局放背景检查并校准电压电流表。",
           "{v}kV {sp}工位的 {p}kW 电源应建立运行记录，记录每次试验的电压、频率、电流、局放和环境条件，便于追溯和故障分析。"]},
 {"key": "supply", "cat": "现场供电", "mode": "direct",
  "title": "{v}kV{sp}现场试验：{p}kW无局放变频电源供电容量与发电机匹配",
  "lead": ["{p}kW 无局放变频电源输入容量约为额定功率的 1.3 倍，即约 {input} kVA；现场供电或发电机容量不足时，满载会掉压或欠压保护。",
           "用发电机供电时选带 AVR 的机组，额定容量留 1.2 倍以上，并注意非线性负载引起的波形畸变；{v}kV {sp}试验前先核对站用电容量。"]},
 {"key": "acceptance", "cat": "验收校准", "mode": "direct",
  "title": "{v}kV{sp}用{p}kW无局放变频电源验收与计量校准",
  "lead": ["验收 {p}kW 无局放变频电源时，应检查空载升压波形、电压/频率精度、背景局放、保护动作、满载老化记录和随机文件；{v}kV {sp}工位还要联调励磁变与分压器。",
           "计量校准通常每年一次，电压表、电流表、频率显示和分压器都要覆盖；校准记录与出厂局放报告一起归档。"]},
 {"key": "install", "cat": "安装布置", "mode": "direct",
  "title": "{v}kV{sp}试验室{p}kW无局放变频电源安装与场地布置",
  "lead": ["{p}kW 电源应安装在通风、干燥、少尘的位置，柜体接地电阻 ≤1Ω；{v}kV {sp}高压试验区与操作台分开，设围栏和门禁联锁。",
           "水冷机型检查管路、水泵和排水；电源与励磁变压器分体布置，滤波器靠近试品；输入电缆按 1.3 倍容量选截面。"]},
]

CALC_EXTRA = [
 "按上述数值，励磁变压器容量应不小于电源额定容量并留 10%–20% 余量；电容分压器额定电压取试验电压的 1.1 倍以上，耦合电容器 100–1000pF，局放仪频带覆盖 20kHz–500kHz。",
 "若采用串联谐振，按 25–40 的品质因数估算，电源只需提供回路损耗；电抗器电感可在 L=1/((2πf)²C) 附近通过抽头或串并联调节，并校核电抗器电流与端电压。",
 "核算时还要注意单位换算：1μF=1000nF=10⁶pF。电容量或电压多写一个零，计算容量会差 10–100 倍；建议用选型表复核后再签订技术协议。",
]

POINTS_A = [
 "现场实施顺序建议为：设备就位并可靠接地→接输入三相 380V→接外置滤波器与励磁变压器→接分压器、耦合电容器和局放仪→不接试品空载升压→测背景局放→接试品并按方案加压。每次升压前确认急停、门锁和接地到位。",
 "配套设备不要漏项：无局放励磁变压器负责升压，补偿电抗器负责降低电源容量，电容分压器测电压，耦合电容器与局放仪测 pC，外置滤波器抑载波，150kW 以上水冷机型还要配水冷机组。",
 "搬运与就位时保留柜体通风和维护空间；输入、输出电缆分开走线，高压引线尽量短；试品外壳、铁芯、低压端和所有测量地端单点汇接，接地电阻 ≤1Ω。",
]

POINTS_B = [
 "试验安全上，{v}kV 属于高压，操作人员应与高压区保持足够距离并设围栏；每次加压前鸣铃警示，加压中禁止人员进入；试验结束先降压回零、断电，再用放电棒放电并接地。",
 "数据记录至少包括：环境温度湿度、输入电压、输出电压电流、试验频率、背景局放、各测量点 pC 值、起始/熄灭电压、试品温度与试验时间；异常波形和报警代码一并保存。",
 "若现场只有单台电源而试品容量偏大，可先评估谐振补偿或分段试验；不要通过提高保护阈值、取消滤波器或缩短升压时间来“凑合”，否则容易损坏电源或得到不可信的局放数据。",
]

POINTS_C = [
 "调试前核对铭牌与订货技术协议：额定容量、频率范围（45–500Hz 或 20–300Hz）、局放等级（≤10pC 或 ≤5pC）、输出电压和冷却方式是否与现场要求一致。",
 "长期停用的设备重新启用前，先清理滤网和绝缘表面，测量绝缘电阻并检查接地，再空载升压 5–10 分钟；环境湿度高时先通风除湿，避免凝露引起局放升高。",
 "若试验中局放读数随周边设备启停而变化，优先排查地环路、悬浮金属物和输入电源谐波；把局放仪信号线与动力电缆分开，必要时在低负荷时段复测。",
]

FAQS_TMPL = [
 ("{v}kV {sp}用 {p}kW 无局放变频电源够不够？", "按本页示例参数估算，直接带载约需 {need_direct} kW，谐振补偿后约需 {need_res} kW；所选 {p}kW 的判定见上文“结论”。实际应以试品实测电容量、试验电压、频率与局放等级复核。"),
 ("{v}kV {sp}试验必须用无局放变频电源吗？", "若试验包含局部放电测量、倍频感应耐压或串联谐振，建议使用无局放变频电源；若只是小容量 50Hz 工频耐压，可按标准和预算比较传统试验变压器方案。"),
 ("这台 {p}kW 电源能同时带多个试品吗？", "要按同时试验的试品总容量、总电流和试验电压重新核算，并考虑并联后的局放背景与接地；一般建议一机一工位或通过切换柜分时试验，避免同时加压相互干扰。"),
]


def _seed(*parts):
    return int(hashlib.md5("|".join(str(x) for x in parts).encode("utf-8")).hexdigest()[:8], 16)


def _fmt(x):
    if x >= 100:
        return "%.0f" % x
    if x >= 10:
        return "%.1f" % x
    return "%.2f" % x


def build_context(sp, v, p, ang):
    name, key, volts, cap0, exp, f, solution, tech = sp
    cap_pf = cap0 * (v / 10.0) ** exp
    cap_f = cap_pf * 1e-12
    ut = float(v)
    s = 2 * math.pi * f * cap_f * (ut * 1000.0) ** 2 / 1000.0  # kVA
    i_test = s / ut if ut else 0.0
    l_h = 1.0 / ((2 * math.pi * f) ** 2 * cap_f)
    p_direct = s * 1.25
    p_res = s * 0.12
    mode = ang["mode"]
    need = p_direct if mode == "direct" else p_res
    rec_p = next((x for x in POWERS if x >= need), None)
    rec_model = MODEL.get(rec_p, "300kW 并机（600kW）")
    margin = (p - need) / need * 100 if need > 0 else 99999
    input_kva = p * 1.3
    i_out = p * 1000.0 / (1.732 * 800.0)
    seed = _seed(key, v, p, ang["key"])
    return {
        "sp": name, "sp_key": key, "v": v, "p": p, "model": MODEL[p], "pslug": PSLUG[p],
        "cap_pf": cap_pf, "cap_nf": _fmt(cap_pf / 1000.0), "ut": ut, "f": f,
        "s": s, "s_s": _fmt(s), "i_test": i_test, "l_h": l_h, "l_s": _fmt(l_h),
        "p_direct": p_direct, "p_res": p_res, "need": need, "mode": mode,
        "rec_model": rec_model, "rec_p": rec_p, "margin": margin,
        "input": input_kva, "iout": i_out, "solution": solution, "tech": tech,
        "seed": seed, "angle_cat": ang["cat"], "angle_key": ang["key"],
    }


def verdict_text(c):
    p, need, rec = c["p"], c["need"], c["rec_model"]
    if need < 8 and p == 10:
        return ("按示例参数估算仅需约 %.2f kW，低于标准功率段下限；实际工程按最小标准机型 %s（10kW）配置即可，"
                "并保留输入、滤波与配套接口余量。若试品电容量或试验电压提高，应重新核算。" % (need, c["model"]))
    if p >= need * 4:
        return ("从容量看 %dkW（%s）远大于本示例工况所需约 %.1f kW，适合多试品共用、扩容或长期连续试验；"
                "若只做本示例试品，选更小功率段更经济。注意电源容量大不等于输出电压自动够，仍需配相应电压等级的励磁变压器和分压器。" % (p, c["model"], need))
    if p >= need * 1.15:
        return ("所选 %dkW（%s）相对本示例估算需求约 %.1f kW，余量约 %.0f%%，可直接覆盖该工况；"
                "若现场环境温度高、连续试验时间长或试品电容量有上浮，建议再核对温升与输入容量。" % (p, c["model"], need, c["margin"]))
    if p >= need * 0.85:
        return ("所选 %dkW（%s）接近本示例估算下限（约 %.1f kW），余量约 %.0f%%，短时试验可用，但不建议长时间满负荷运行；"
                "建议升一档或通过补偿电抗器降低电源容量需求，并在合同中约定试验工况。" % (p, c["model"], need, c["margin"]))
    return ("所选 %dkW（%s）不足以直接覆盖本示例估算需求（约 %.1f kW）。建议选 %s，或采用串联谐振补偿后按约 %.1f kW 校核；"
            "若确需用现有 %dkW 电源，应降低试验电压、分段试验或增加补偿，并先做容量核算书。" % (p, c["model"], need, rec, c["p_res"], p))


def equation_text(c):
    cap_note = "（按 %s 在 %gkV 下的示例电容量）" % (c["sp"], c["v"])
    s = ("按示例电容量 C = %s nF%s、试验电压 U_t = %g kV、试验频率 f = %g Hz 计算："
         "试品视在功率 S = 2πfCU² ≈ %s kVA，试验电流 I = S/U ≈ %.2f A；"
         "直接带载所需电源容量约 S×1.25 = %.1f kW，采用串联谐振（等效品质因数 25）时电源仅需约 %.1f kW。") % (
         c["cap_nf"], cap_note, c["ut"], c["f"], c["s_s"], c["i_test"], c["p_direct"], c["p_res"])
    if c["l_h"] > 5000:
        res = ("对应 %gHz 谐振电感约 %s H，电感量过大，工程上通常不采用串联谐振，直接用小容量电源试验更合适。" % (c["f"], c["l_s"]))
    else:
        res = ("在 %gHz 下对应谐振电感 L = 1/((2πf)²C) ≈ %s H；所选 %dkW 电源输入容量按 1.3 倍准备约 %.0f kVA，"
               "800V 三相输出等效线电流约 %.1f A。" % (c["f"], c["l_s"], c["p"], c["input"], c["iout"]))
    return s + res


def make_article(idx, sp, v, p, ang):
    c = build_context(sp, v, p, ang)
    c["need_direct"] = "%.2f" % c["p_direct"] if c["p_direct"] < 10 else "%.1f" % c["p_direct"]
    c["need_res"] = "%.2f" % c["p_res"] if c["p_res"] < 10 else "%.1f" % c["p_res"]
    for k in ("need",):
        c[k] = c[k]
    title = ang["title"].format(**c)
    desc = ("围绕 %d kV %s 与 %d kW 无局放变频电源（%s），给出%s的核算、配置与现场要点；"
            "示例电容量 %s nF，估算试品容量 %s kVA，直接带载需约 %.1f kW。" % (
                v, c["sp"], p, c["model"], ang["cat"], c["cap_nf"], c["s_s"], c["p_direct"]))
    kw = "%d kV %s无局放变频电源,%s无局放变频电源,%dkW无局放变频电源,%s" % (
        v, c["sp"], c["sp"], p, ang["cat"])
    slug = "a%05d-%s-%dkv-%dkw-%s" % (idx, c["sp_key"], v, p, ang["key"])
    secs = []
    secs.append(("一、工况与目标", [ang["lead"][0].format(**c), ang["lead"][1].format(**c)]))
    calc_extra = CALC_EXTRA[c["seed"] % len(CALC_EXTRA)]
    secs.append(("二、容量与参数核算", [equation_text(c), calc_extra]))
    # angle-specific deeper paragraph generated by rotating generic but angle-linked sentences
    angle_body = [
        "结合本页“%s”角度，%d kV %s 的试验应把电源、励磁变压器、滤波器、分压器与局放仪作为一个回路统一校核；%s 的容量与电压等级只是入口参数，最终以试品实测电容量和试验方案为准。" % (
            ang["cat"], v, c["sp"], c["model"]),
        "在执行层面，%s %d kW 主机的额定输出、频率步进与保护阈值应与 %d kV %s 的试验流程一致；每次变更试品或接线后，先空载确认电压与频率，再接入试品。" % (
            c["model"], p, v, c["sp"]),
    ]
    secs.append(("三、%s要点" % ang["cat"], [angle_body[c["seed"] % 2], angle_body[(c["seed"] + 1) % 2]]))
    pts = [POINTS_A, POINTS_B, POINTS_C][c["seed"] % 3]
    secs.append(("四、配套与现场实施", [x.format(**c) for x in pts]))
    secs.append(("五、结论", [verdict_text(c)]))
    return {
        "idx": idx, "slug": slug, "title": title, "desc": desc, "kw": kw,
        "cat": ang["cat"], "angle_key": ang["key"], "v": v, "p": p,
        "sp": c["sp"], "sp_key": c["sp_key"], "model": c["model"], "solution": c["solution"],
        "tech": c["tech"], "secs": secs, "ctx": c,
        "faqs": [(q.format(**c), a.format(**c)) for q, a in FAQS_TMPL],
    }


def _build_pool():
    pool = []
    for sp in SPECIMENS:
        name, key, volts, cap0, exp, f, solution, tech = sp
        for v in volts:
            for p in POWERS:
                for ang in ANGLES:
                    pool.append((sp, v, p, ang))
    return pool


def generate(target=TARGET):
    pool = _build_pool()
    # 均匀抽取 target 篇，保证各试品/电压/功率/角度维度的覆盖
    n = len(pool)
    if target >= n:
        chosen = pool
    else:
        step = n / float(target)
        seen = set()
        chosen = []
        i = 0
        while len(chosen) < target and i < n:
            idx = int(i * step)
            if idx not in seen:
                seen.add(idx)
                chosen.append(pool[idx])
            i += 1
        # 由于取整可能少于 target，补齐尾部未选元素
        j = 0
        while len(chosen) < target and j < n:
            if j not in seen:
                seen.add(j)
                chosen.append(pool[j])
            j += 1
    arts = []
    for i, (sp, v, p, ang) in enumerate(chosen, 1):
        arts.append(make_article(i, sp, v, p, ang))
    return arts


MASS_ARTICLES = generate()
MASS_BY_SLUG = {a["slug"]: a for a in MASS_ARTICLES}
# 供同试品/同电压内链查找
MASS_INDEX = {}
for a in MASS_ARTICLES:
    MASS_INDEX.setdefault((a["sp_key"], a["v"]), []).append(a)
