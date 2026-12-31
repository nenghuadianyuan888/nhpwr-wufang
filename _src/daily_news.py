# -*- coding: utf-8 -*-
"""无局放变频电源 — 每日 10 篇新闻/技术资讯的确定性生成器。
同一天任一时刻、任一次构建都生成完全相同的内容；从 START_DATE 到目标日期逐日补全（自愈式）。
"""
import hashlib
import datetime

START_DATE = datetime.date(2026, 12, 20)

SPECIMENS = ["电力变压器", "干式变压器", "电流互感器", "电压互感器", "交联电缆", "GIS 组合电器", "开关柜", "发电机", "电抗器", "调相机"]
SPECIMENS_EN = ["power transformer", "dry-type transformer", "current transformer", "voltage transformer", "XLPE cable", "GIS", "switchgear", "generator", "reactor", "synchronous condenser"]
VOLTS = ["10kV", "35kV", "66kV", "110kV", "220kV", "500kV", "40.5kV", "6kV"]
POWERS = [10, 20, 30, 50, 100, 150, 200, 300]
FREQS = [100, 150, 200, 300, 50]

MODEL_OF = {10: "NHJF3-10K", 20: "NHJF3-20K", 30: "NHJF3-30K", 50: "NHJF3-50K", 100: "NHJF3-100K", 150: "NHJF3-150K", 200: "NHJF3-200K", 300: "NHJF3-300K"}

ANGLES = [
 {"key": "xuanxing",
  "tpl": "{volt} {spec} 试验用无局放变频电源怎么选：{power}kW 够不够",
  "intro": "最近有客户咨询 {volt} {spec} 例行试验该配多大功率的无局放变频电源。本文结合现场参数，以 {power}kW（{model}）为例说明选型思路，供同类试品参考。",
  "secs": [
    ("先算试品需要多少容量", ["试验容量按 Q=2πfCU² 估算：C 取 μF、U 取 kV、f 取 Hz 时，结果单位为 kVA。{spec} 的试验电压通常按铭牌短时工频耐受电压选取，频率取 100–200Hz 可避免铁芯饱和。", "以 {volt} 等级 {spec} 为例，电容量一般在 0.005–0.05μF 量级，试验电压取 2 倍额定电压附近，估算容量多在 30–80kVA 之间，乘 1.2 倍余量后 {power}kW 机型可以覆盖多数工况。"]),
    ("再看频率、局放与配套", ["感应耐压要求电源在 100–200Hz 连续可调、0.1Hz 步进；局放测量要求电源自身局放 ≤10pC、失真 ≤3%，试验回路背景应低于试品限值的 50%。", "{model} 输出 0–800V 隔离、45–500Hz，既可直连升压变做感应耐压，也可配电抗器组成谐振回路，降低大电容试品的容量需求。"]),
    ("现场条件别忽略", ["{power}kW 电源输入容量需 ≥{need} kVA 三相 380V 供电，现场站用变或发电机容量不足时应提前核算，否则升压过程中会出现欠压报警。", "试验区域要单独接地，接地电阻 ≤1Ω，分压器、检测阻抗与试品单点接地，才能把背景局放压到 5pC 以下。"]),
  ],
  "bullets": ["试品电容量、试验电压、试验频率是选型三要素", "额定容量留 1.2–1.3 倍余量", "局放等级按试品要求选 ≤10pC 或 ≤5pC", "现场供电容量取电源额定 1.3 倍以上"],
  "en_tpl": "How to size a PD-free VFD for {volt} {spec} testing: is {power} kW enough?",
  "en_intro": "A common question: which rating of partial-discharge-free VFD should be used for {volt} {spec} routine tests? Using a {power} kW ({model}) unit as an example, this note outlines the sizing approach.",
  "en_points": ["Capacity follows Q = 2πfCU² with a 1.2–1.3 margin.", "Induced withstand needs 100–200 Hz in 0.1 Hz steps.", "Source PD should be ≤10 pC with THD ≤3%.", "Site supply should be at least 1.3× the source rating."]},
 {"key": "rongliang",
  "tpl": "{spec} {volt} 感应耐压容量核算：以 {power}kW 无局放变频电源为例",
  "intro": "{volt} {spec} 的感应耐压容量怎么算才准确？本文用 {power}kW（{model}）做算例，把公式、单位换算和余量系数一次讲清。",
  "secs": [
    ("公式与单位", ["Q=2πfCU²，C 用 μF、U 用 kV、f 用 Hz 时，Q(kVA)≈2πf·C·U²÷1000。很多现场算错是因为把 pF 直接当 μF，或者用了线电压而不是实际加在试品上的电压。", "对于 {spec}，试验电压取标准规定的感应耐压值，频率取 {freq}Hz 时，可以先按估算电容快速得到容量区间，再核对铭牌。"]),
    ("算例", ["假设 {volt} {spec} 电容量为 0.02μF，感应耐压 2 倍额定电压，频率 {freq}Hz，则 Q≈2π×{freq}×0.02×U²÷1000，具体数值可由能华工程师按铭牌参数代入。", "若计算结果接近 {power}kW，建议向上选一档，因为励磁变压器效率、电缆压降和现场电压偏低都会吃掉余量。"]),
    ("容量不够会怎样", ["容量不足时，电源进入限流或过载保护，电压升不到试验值；强行升压会导致波形失真增大、局放测值偏高。", "另一个常见误区是只看电源容量而忽略励磁变容量：励磁变容量应不小于电源容量，否则同样升不上压。"]),
  ],
  "bullets": ["C 用 μF、U 用 kV，避免单位错位", "余量：短时 1.2 倍、连续 1.3 倍", "励磁变容量 ≥ 电源容量", "电压升不上去先查容量与变比"],
  "en_tpl": "Capacity calculation for {volt} {spec} induced withstand: a {power} kW example",
  "en_intro": "How to calculate the induced-withstand capacity for {volt} {spec} accurately, using a {power} kW ({model}) source as a worked example.",
  "en_points": ["Q = 2πfCU² with C in μF and U in kV.", "Apply 1.2–1.3 margin.", "Excitation transformer must match source rating.", "Undersized capacity causes current limiting and high distortion."]},
 {"key": "xianchang",
  "tpl": "{spec} 试验现场：{power}kW 无局放变频电源配置清单与接线要点",
  "intro": "去 {volt} {spec} 试验现场，{power}kW 无局放变频电源（{model}）该带哪些配套设备、怎么接线？这份清单可直接照做。",
  "secs": [
    ("设备清单", ["主机 {model} 一台，外置无局放滤波器一套；励磁变压器（变比按试验电压/800V 选）；补偿电抗器按试品电容选；电容分压器（分压比 1000:1）；数字局放仪；放电棒、接地棒与屏蔽电缆。", "现场供电按 {need} kVA 准备，配电箱配 200A 级断路器，不使用带漏电保护的开关。"]),
    ("接线顺序", ["先接保护地，再接电源输出到励磁变低压侧，励磁变高压接试品高压端，低压端套管短路接地；分压器并联在试品上，局放仪接检测阻抗。", "所有接地单点汇接到试验地网，接地线短而粗；高压引线尽量短，不与电源电缆并行。"]),
    ("加压与记录", ["上电自检后先测背景局放，应 ≤5pC；以 0.1Hz 步进找谐振点或以 1kV/s 升压至试验电压，保持规定时间。", "记录各级电压下的局放量、起始电压和终止电压，试验结束后降压回零、断电、放电并接地。"]),
  ],
  "bullets": ["先接地后接线", "分压器并联、检测阻抗靠近局放仪", "背景局放 ≤5pC 再升压", "试验后放电接地再拆线"],
  "en_tpl": "{spec} site test with a {power} kW PD-free VFD: checklist and wiring",
  "en_intro": "What to bring and how to wire a {power} kW ({model}) PD-free VFD for an on-site {volt} {spec} test.",
  "en_points": ["Source, external filter, excitation transformer, reactor, divider and PD detector.", "Prepare {need} kVA supply without residual-current protection.", "Earth first, then wire; single-point earthing.", "Check background PD before raising voltage."]},
 {"key": "guzhang",
  "tpl": "{spec} 试验局放背景偏高？先从接地和滤波查起",
  "intro": "{volt} {spec} 做局放试验时背景值降不下来，是现场最常见的困扰。本文按排查顺序给出可执行的方法，帮助把背景压到 5pC 以下。",
  "secs": [
    ("先判断干扰来自哪里", ["断开试品，只保留电源和分压器测背景：若此时背景仍高，干扰来自电源或电网侧；若背景正常，则问题在试品或高压引线。", "用频谱或听声音辅助判断：附近有变频器、电焊机、行车运行时背景会明显升高，可关闭后复测。"]),
    ("接地与屏蔽", ["检查是否单点接地：机柜保护地、分压器地、试品地和检测阻抗地应汇接到同一点，禁止串接或借用中性线。", "高压引线使用屏蔽线并尽量短，检测阻抗接地线短而粗；外置滤波器外壳可靠接地，输入输出电缆分开走线。"]),
    ("设备侧措施", ["在电网侧加隔离变压器，输出侧使用外置无局放滤波器；必要时加装屏蔽隔离变，并将试验安排在夜间低负荷时段。", "若背景仍高于试品限值的 50%，可考虑把电源局放等级升级为 ≤5pC 定制版。"]),
  ],
  "bullets": ["先断试品测背景定位干扰源", "单点接地、短而粗的接地线", "外置滤波器外壳必须接地", "避开变频器、电焊机等干扰源"],
  "en_tpl": "High PD background during {spec} testing? Check earthing and filtering first",
  "en_intro": "Background PD that will not drop is the most common on-site problem in {volt} {spec} PD testing. This note gives an ordered troubleshooting method.",
  "en_points": ["Disconnect the specimen to locate the noise source.", "Single-point earthing with short thick conductors.", "Earth the external filter enclosure.", "Test at night or away from inverters and welders."]},
 {"key": "duibi",
  "tpl": "无局放变频电源 vs 工频试验变压器：{spec} 试验怎么选",
  "intro": "做 {volt} {spec} 试验，是继续用工频试验变压器，还是换成 {power}kW 无局放变频电源？从局放、调频、体积和能耗四个方面对比。",
  "secs": [
    ("局放与波形", ["工频试验变本身局放背景通常较高，现场实测常在 20–30pC，难以满足 ≤10pC 的局放出厂要求；无局放变频电源保证 ≤10pC，失真 ≤3%，背景更容易做到 5pC 以下。", "变频电源还可同步做 100–200Hz 感应耐压和局放测量，一机多用。"]),
    ("调频与调压", ["工频试验变只能输出 50Hz 固定频率，无法做倍频感应耐压；无局放变频电源 45–500Hz（可定制 20–300Hz）0.1Hz 步进，自动找谐振点。", "触摸屏设定电压与升压速率后自动完成升压、保持和降压，减少人为误差。"]),
    ("体积、能耗与配套", ["同等容量下变频电源重量和体积约为工频试验变的 1/3，运输和装车方便；效率 ≥85%，100kW 输出时自身损耗约 15–18kW，远低于工频调压器的损耗。", "既可直连升压变做小容量试验，也可配谐振电抗器做电缆、GIS 大容量试验。"]),
  ],
  "bullets": ["工频试验变背景局放偏高", "变频电源支持 100–200Hz 感应耐压", "体积约为工频系统 1/3", "一机多用：直连或谐振均可"],
  "en_tpl": "PD-free VFD vs power-frequency test transformer for {spec} testing",
  "en_intro": "Comparing a power-frequency test transformer with a {power} kW PD-free VFD for {volt} {spec} testing.",
  "en_points": ["Lower PD background (≤10 pC, often ≤5 pC).", "Variable frequency for induced withstand.", "About one third the volume.", "Usable directly or in a resonant circuit."]},
 {"key": "pinlv",
  "tpl": "{spec} 感应耐压频率为何取 {freq}Hz：工程师笔记",
  "intro": "为什么 {volt} {spec} 的感应耐压要用 {freq}Hz 而不是 50Hz？从铁芯磁通、试验时间和电源输出三个角度说明。",
  "secs": [
    ("磁通与饱和", ["铁芯磁通 Φ 与 U/f 成正比。50Hz 下把电压升到额定值的 1.5–2 倍，磁通同样超过 1.5–2 倍，铁芯进入饱和区，励磁电流急剧增大、波形畸变，无法继续升压。", "把频率提高到 100–200Hz（工程常用 150Hz 附近），磁通回落到设计值附近，就能在不饱和的前提下检验匝间、层间绝缘。"]),
    ("试验时间折算", ["试验时间与频率成反比：f 取 {freq}Hz 时，时间为 120×50/{freq} 秒，且不少于 15s；频率太高时时间缩短，对电源的调频能力要求更高。", "实际执行应以技术协议和标准为准，通常从 1/3 试验电压起监控局放。"]),
    ("对电源的要求", ["电源应在 45–500Hz 连续可调、0.1Hz 步进，输出失真 ≤3%；{model} 满足上述要求，并可在 100–200Hz 区间平稳运行。", "频率越高，试品和电缆的容性电流越大，容量校核时要按实际频率重新计算。"]),
  ],
  "bullets": ["感应耐压用 100–200Hz 避开磁饱和", "时间按 120×50/f 折算", "频率高时容性电流增大", "电源需支持 0.1Hz 步进"],
  "en_tpl": "Why {spec} induced withstand uses {freq} Hz: an engineer's note",
  "en_intro": "Why {volt} {spec} induced-withstand tests run at {freq} Hz instead of 50 Hz.",
  "en_points": ["Core flux is proportional to U/f.", "100–200 Hz avoids saturation.", "Test time scales as 120×50/f.", "The source must tune in 0.1 Hz steps."]},
 {"key": "wenda",
  "tpl": "{volt} {spec} 局放试验 10 个常见问题（{power}kW 机型）",
  "intro": "把 {volt} {spec} 局放试验中最常被问到的 10 个问题整理在一起，并给出 {power}kW（{model}）对应的回答，方便选型和现场操作时对照。",
  "secs": [
    ("关于选型", ["Q1：{power}kW 够不够？——取决于试品电容量与试验电压，按 Q=2πfCU² 计算后留 1.2 倍余量。Q2：能不能并机？——可以，同系列可并机至 600kW。Q3：局放等级能定制吗？——可定制 ≤5pC。", "Q4：频率范围怎么选？——常规 45–500Hz，电缆为主选 20–300Hz。Q5：现场供电不够怎么办？——用发电机或稳压电源，容量 ≥1.3 倍额定。"]),
    ("关于操作", ["Q6：升压速率多少？——一般 1kV/s，必要时可调。Q7：怎么找谐振点？——0.1Hz 步进自动扫频，也可手动。Q8：试验中过流跳闸怎么办？——先查试品是否击穿、回路是否失配。", "Q9：背景局放高怎么处理？——单点接地、加滤波器、避开干扰源。Q10：试验后要注意什么？——降压回零、断电、放电接地后再拆线。"]),
    ("更多问题", ["如果上面的回答没有覆盖您的情况，可以把试品铭牌、电容量、试验电压和目标局放量发给能华工程师，我们会在 48 小时内给出选型计算书与配置清单。", "常用资料包括选型对照表、容量计算书模板和现场作业指导书，可在网站资料下载栏目索取。"]),
  ],
  "bullets": ["先算容量再选功率段", "并机可扩至 600kW", "0.1Hz 步进自动扫频", "试验后放电接地再拆线"],
  "en_tpl": "10 common questions about {volt} {spec} PD testing ({power} kW units)",
  "en_intro": "Ten frequently asked questions on {volt} {spec} partial discharge testing, answered for a {power} kW ({model}) source.",
  "en_points": ["Size by Q = 2πfCU² with 1.2 margin.", "Parallelable to 600 kW.", "0.1 Hz step auto resonance search.", "Discharge and earth after testing."]},
 {"key": "peitao",
  "tpl": "{power}kW 无局放变频电源配套励磁变、电抗器、分压器怎么配",
  "intro": "买回 {power}kW 无局放变频电源（{model}）只是第一步，励磁变压器、补偿电抗器、电容分压器与局放仪怎么配，直接决定 {volt} {spec} 试验能否做到位。",
  "secs": [
    ("励磁变压器", ["励磁变容量应不小于电源容量，变比按试验电压/800V 选取；局放量 ≤5pC，高压侧输出按试品电压选 3/6/10/20/50/100kV 等多抽头。", "容量不足时会出现升压困难、波形失真；变比过高时电源调节分辨率下降，宜选接近常用试验电压的抽头。"]),
    ("补偿电抗器与分压器", ["电抗器按 L=1/(4π²f²C) 选择，电流不小于回路电流 I=2πfCU；多节串并联可适配不同电容与频率。", "电容分压器分压比 1000:1，额定电压不低于试验电压，电容量 100–1000pF，既测电压又作为局放检测的耦合电容。"]),
    ("局放仪", ["局放仪灵敏度 0.1pC，频带 20–500kHz，试验前用方波校准器标定刻度系数。", "检测阻抗应靠近局放仪，接地与试验地网单点相连，避免引入干扰。"]),
  ],
  "bullets": ["励磁变容量 ≥ 电源容量", "电抗器 L=1/(4π²f²C)", "分压器 1000:1、100–1000pF", "局放仪灵敏度 0.1pC"],
  "en_tpl": "Matching excitation transformer, reactor and divider to a {power} kW PD-free VFD",
  "en_intro": "How to match the excitation transformer, compensation reactor, divider and PD detector to a {power} kW ({model}) source for {volt} {spec} testing.",
  "en_points": ["Excitation transformer rating ≥ source rating.", "Reactor L = 1/(4π²f²C).", "Divider 1000:1, 100–1000 pF.", "PD detector sensitivity 0.1 pC."]},
 {"key": "biaozhun",
  "tpl": "{spec} 交接试验标准要点：GB 50150 怎么要求",
  "intro": "{volt} {spec} 交接试验要满足哪些要求？本文按 GB 50150 的框架整理试验项目、电压和时间要点，并说明 {power}kW 无局放变频电源在其中的作用。",
  "secs": [
    ("试验项目", ["交接试验通常包括绝缘电阻测量、介质损耗因数测量、交流耐压试验和局部放电测量（变压器类）。不同试品的试验电压和持续时间按标准表格选取。", "对 {spec} 而言，交流耐压或感应耐压是必做项目；局放测量用于发现绝缘内部缺陷，需在耐压过程中同步进行。"]),
    ("试验设备要求", ["标准要求试验电压波形接近正弦，频率可调时感应耐压优先采用 100–200Hz；试验回路的背景局放应低于试品允许值的一定比例。", "{model} 输出失真 ≤3%、局放 ≤10pC，满足标准对试验电源波形与背景的要求。"]),
    ("现场执行", ["试验前核对铭牌与试验方案，做好验电、放电、接地和安全围栏；试验中记录电压、频率、时间和局放量。", "试验报告应包含环境条件、设备编号、校验有效期和结论，作为移交资料归档。"]),
  ],
  "bullets": ["感应耐压优先 100–200Hz", "回路背景局放低于试品限值", "记录电压、频率、时间、局放量", "报告包含环境条件和设备编号"],
  "en_tpl": "{spec} acceptance testing: key points of GB 50150",
  "en_intro": "Key requirements of GB 50150 for {volt} {spec} acceptance testing and the role of a {power} kW ({model}) PD-free VFD.",
  "en_points": ["Insulation resistance, tan δ, AC withstand and PD measurement.", "Induced withstand prefers 100–200 Hz.", "Background PD below a fraction of the specimen limit.", "Records: voltage, frequency, time and PD."]},
 {"key": "yingyong",
  "tpl": "无局放变频电源在 {spec} 出厂试验中的应用进展（{power}kW）",
  "intro": "随着 {volt} {spec} 对局放要求提高，制造厂和检测单位越来越多地采用 {power}kW 级无局放变频电源替代传统工频试验系统。本文梳理应用进展与趋势。",
  "secs": [
    ("从工频到变频", ["早期出厂试验依赖工频试验变压器和调压器，设备笨重、局放背景高，难以满足 ≤10pC 的局放出厂要求。", "无局放变频电源把整流、逆变、隔离输出和滤波集成到机柜中，{model} 这样的 {power}kW 机型已能覆盖多数 {spec} 的感应耐压与局放试验。"]),
    ("成套化与自动化", ["越来越多项目要求电源、励磁变、电抗器、分压器和局放仪成套供货，并配触摸屏自动升压、自动记录。", "自动扫频和自动调谐功能减少了人为操作误差，试验数据可导出形成报告。"]),
    ("未来趋势", ["一是局放等级向 ≤5pC 发展，二是并机扩容满足 500kV 试品，三是与实验室管理系统对接实现数据可追溯。", "对用户而言，选型时应优先考虑可并机、可升级、配套齐全的机型，避免二次投资。"]),
  ],
  "bullets": ["变频电源替代工频试验变", "成套供货减少接口问题", "自动升压与自动记录", "可并机、可升级的机型更保值"],
  "en_tpl": "PD-free VFDs in {spec} factory testing: latest practice ({power} kW)",
  "en_intro": "Manufacturers and test centres increasingly replace power-frequency test sets with {power} kW ({model}) PD-free VFDs for {volt} {spec} testing.",
  "en_points": ["Lower PD background than mains-frequency sets.", "Turnkey supply with excitation transformer and detector.", "Automatic voltage ramp and data logging.", "Parallel and upgrade capability protects investment."]},
]


def _h(*parts):
    return int(hashlib.md5("|".join(str(p) for p in parts).encode()).hexdigest(), 16)


def _fmt(s, slots):
    return s.format(**slots)


def _day_items(d, dayno):
    items = []
    for idx, ang in enumerate(ANGLES):
        base = _h(d.isoformat(), ang["key"])
        spec_i = (dayno * 3 + idx * 5) % len(SPECIMENS)
        volt = VOLTS[(dayno + idx * 3) % len(VOLTS)]
        power = POWERS[(dayno * 2 + idx * 3) % len(POWERS)]
        freq = FREQS[(dayno + idx) % len(FREQS)]
        slots = {"spec": SPECIMENS[spec_i], "volt": volt, "power": power, "freq": freq,
                 "model": MODEL_OF[power], "need": int(power * 1.3)}
        title = _fmt(ang["tpl"], slots)
        desc = _fmt(ang["intro"], slots)[:110]
        body = ['<p class="lead">%s</p>' % _fmt(ang["intro"], slots)]
        for si, (h, paras) in enumerate(ang["secs"]):
            hh = _fmt(h, slots)
            body.append("<h2>%s</h2>" % hh)
            p = paras[(base + si) % len(paras)]
            body.append("<p>%s</p>" % _fmt(p, slots))
        body.append("<h2>要点速览</h2><ul>%s</ul>" % "".join("<li>%s</li>" % b for b in ang["bullets"]))
        body.append('<h2>需要选型支持？</h2><p>提供试品类型、电容量、试验电压与目标局放量，能华工程师 48 小时内给出容量核算、机型建议与报价。电话 0531-68684888，手机/微信 18766446695。</p>')
        en_slots = dict(slots, spec=SPECIMENS_EN[spec_i])
        en_title = _fmt(ang["en_tpl"], en_slots)
        en_body = ['<p class="lead">%s</p>' % _fmt(ang["en_intro"], en_slots)]
        en_body.append("<h2>Key points</h2><ul>%s</ul>" % "".join("<li>%s</li>" % b for b in ang["en_points"]))
        en_body.append("<p>Jinan Nenghua Electromechanical Equipment Co., Ltd. — Tel 0531-68684888, WeChat/WhatsApp +8618766446695.</p>")
        items.append({
            "date": d, "idx": idx + 1, "key": ang["key"],
            "slug": "%s-%s-%02d" % (ang["key"], d.strftime("%Y%m%d"), idx + 1),
            "title": title, "desc": desc, "body": "".join(body),
            "title_en": en_title, "desc_en": _fmt(ang["en_intro"], en_slots)[:110], "body_en": "".join(en_body),
            "slots": slots,
            "img": "prod-%s" % slots["model"],
        })
    return items


def generate(until=None, start=None):
    """返回 start..until 每天 10 篇的扁平列表（按日期升序，同日按 1..10）。"""
    start = start or START_DATE
    until = until or datetime.date.today()
    out = []
    dayno = 0
    d = start
    while d <= until:
        out.extend(_day_items(d, dayno))
        dayno += 1
        d += datetime.timedelta(days=1)
    return out
