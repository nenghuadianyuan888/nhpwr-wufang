# -*- coding: utf-8 -*-
"""无局放变频电源站 — 基础数据：公司、产品、配套、下载、关于。"""

HOST = "wufang.nhpwr.com"
SITE_URL = "https://" + HOST

COMPANY = {
    "name": "济南能华机电设备有限公司",
    "short": "能华机电",
    "en": "Jinan Nenghua Electromechanical Equipment Co., Ltd.",
    "en_short": "Nenghua Power",
    "addr": "济南市高新区联合财富广场1号楼1506",
    "addr_en": "Room 1506, Building 1, Lianhe Caifu Plaza, High-tech Zone, Jinan, Shandong, China",
    "tel": "0531-68684888",
    "mobile": "18766446695",
    "whatsapp": "+8618766446695",
    "email": "18766446695@163.com",
    "wechat": "18766446695",
    "hours": "周一至周六 08:30–18:00",
    "hours_en": "Mon–Sat 08:30–18:00 (CST)",
}

# NHJF3 系列 8 个功率段。10K 参数来自能华公开产品页；其余功率段电气制式相同，容量与推荐配置按功率段给出，
# 标注“可按技术协议定制”的项在出厂试验报告中确认。
PRODUCTS = [
    {"slug": "nhjf3-10k", "model": "NHJF3-10K", "power": 10, "img": "10k", "tag": "小功率 · 便携试验",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷", "cooling_en": "forced air",
     "apps": "配电变压器、电压互感器、小容量干变例行试验", "apps_en": "distribution transformers, voltage transformers, small dry-type transformers",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "10kW 三相三线 380V 输入、三相四线 0–800V 隔离输出，局放量 ≤10pC，适合 10kV 配电变压器与互感器的例行感应耐压与局放试验。"},
    {"slug": "nhjf3-20k", "model": "NHJF3-20K", "power": 20, "img": "20k", "tag": "常用容量",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷", "cooling_en": "forced air",
     "apps": "10–35kV 干式变压器、电流/电压互感器", "apps_en": "10–35 kV dry transformers, current/voltage transformers",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "20kW 容量覆盖 10–35kV 干式变压器与互感器的感应耐压和局放试验，主机与励磁变压器分体，滤波器外置便于就近靠近试品布置。"},
    {"slug": "nhjf3-30k", "model": "NHJF3-30K", "power": 30, "img": "30k", "tag": "性价比段",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷", "cooling_en": "forced air",
     "apps": "35kV 及以下变压器、开关柜、电缆短段", "apps_en": "transformers up to 35 kV, switchgear, short cable lengths",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "30kW 无局放变频电源，常用作 35kV 及以下变压器、开关柜与短段电缆的交流耐压与局放试验电源，可配谐振电抗器组成串联谐振系统。"},
    {"slug": "nhjf3-50k", "model": "NHJF3-50K", "power": 50, "img": "50k", "tag": "主力容量",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷", "cooling_en": "forced air",
     "apps": "35–110kV 变压器、互感器、GIS 局放试验", "apps_en": "35–110 kV transformers, instrument transformers, GIS PD tests",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "50kW 主力容量段，满足 110kV 及以下变压器、互感器感应耐压与 110kV GIS 现场局放试验，支持 0.1Hz 步进扫频自动找谐振点。"},
    {"slug": "nhjf3-100k", "model": "NHJF3-100K", "power": 100, "img": "100k", "tag": "最畅销",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷", "cooling_en": "forced air",
     "apps": "110–220kV 变压器、长电缆、GIS 试验", "apps_en": "110–220 kV transformers, long cables, GIS",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "100kW 无局放变频电源是变电站现场试验与制造厂出厂试验的主力机型，输出 0–800V 隔离、45–500Hz，局放量 ≤10pC，可带载电抗器、分压器与局放仪成套交付。"},
    {"slug": "nhjf3-150k", "model": "NHJF3-150K", "power": 150, "img": "150k", "tag": "大容量试验",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷/水冷", "cooling_en": "air / water",
     "apps": "220kV 变压器、电抗器、GIS 工频耐压", "apps_en": "220 kV transformers, reactors, GIS",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "150kW 大容量试验电源，适用于 220kV 变压器、电抗器与 GIS 的感应耐压、局部放电及交流耐压试验，支持较长时间连续运行。"},
    {"slug": "nhjf3-200k", "model": "NHJF3-200K", "power": 200, "img": "200k", "tag": "制造厂出厂试验",
     "price_hint": "含税含运 · 询价", "cooling": "强制风冷/水冷", "cooling_en": "air / water",
     "apps": "大型变压器、电缆系统、科研实验室", "apps_en": "large transformers, cable systems, laboratories",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "200kW 无局放变频电源面向大型变压器制造厂出厂试验与科研实验室，可与励磁变压器、补偿电抗器组构成大容量串联谐振试验系统。"},
    {"slug": "nhjf3-300k", "model": "NHJF3-300K", "power": 300, "img": "300k", "tag": "旗舰 · 并机",
     "price_hint": "含税含运 · 询价", "cooling": "水冷", "cooling_en": "water",
     "apps": "500kV 变压器、超长电缆、省级检测中心", "apps_en": "500 kV transformers, long cables, provincial test centres",
     "freq": "45–500Hz（可定制 20–300Hz）", "freq_en": "45–500 Hz (optional 20–300 Hz)",
     "desc": "300kW 旗舰机型，水冷强制散热，支持两台并机扩容至 600kW，适合 500kV 变压器、超长电缆现场试验与省级检测中心成套系统。"},
]

# 各型号共用的技术参数（10K 来自公开样本；其余功率段同制式，容量相关项按型号标注）
def product_params(p):
    pw = p["power"]
    big = pw >= 150
    extra = "冷却：%s；支持并机扩容" % p["cooling"]
    return [
        ("型号", p["model"], "ok"),
        ("额定容量", "%d kW / %d kVA" % (pw, pw), "ok"),
        ("输入电源", "三相三线 + 地线 380V±10%，50/60Hz", "ok"),
        ("输出电压", "三相四线 + 地线 隔离 0–800V（L-N）", "ok"),
        ("频率范围", "45–500Hz 连续可调，0.1Hz 步进", "可定制 20–300Hz"),
        ("额定局放量", "≤10pC（电源侧）", "可定制 ≤5pC"),
        ("波形失真度", "≤3%（阻性负载）", "ok"),
        ("电压稳定度", "≤±1%", "ok"),
        ("频率稳定度", "≤±0.01%", "ok"),
        ("效率", "≥85%", "额定负载下"),
        ("控制方式", "10 寸触摸屏，手动调频/升压、自动调谐", "可选 PLC/上位机通讯"),
        ("调压方式", "三相独立 H 桥 SPWM 逆变，隔离变压器升压", "ok"),
        ("保护功能", "过流、短路、过载、过热保护", "ok"),
        ("抗电强度", "AC1500V / 1min", "ok"),
        ("绝缘电阻", "≥20MΩ（DC1000V）", "ok"),
        ("冷却方式", p["cooling"], extra),
        ("工作环境", "温度 -20~45℃，相对湿度 ≤90%RH（无凝露），海拔 ≤2000m", "高海拔/防爆可定制"),
        ("外形尺寸", "标准 19 寸机柜并柜（尺寸随功率段变化，详见外形图）", "以技术协议为准"),
    ]

SOLUTIONS_INDEX = [
    "电力变压器（油浸/干式）", "互感器（PT/CT）", "电力电缆", "GIS 组合电器", "开关柜", "发电机", "科研实验室", "其他",
]

ACCESSORIES = [
    {"name": "无局放励磁变压器", "name_en": "PD-free excitation transformer", "role": "把变频电源 0–800V 输出升至试验所需电压，隔离耐压、低局放",
     "spec": "5kVA–300kVA，输出 3kV–100kV，局放量 ≤5pC，可定制双绕组"},
    {"name": "补偿（谐振）电抗器", "name_en": "Compensation reactor", "role": "与试品电容在试验频率下谐振，降低电源视在功率需求",
     "spec": "固定/可调电抗 10–500H，额定电流 5–100A，连续可调可选"},
    {"name": "电容分压器", "name_en": "Capacitive divider", "role": "测量试验电压并提取局放信号，接局放仪与峰值电压表",
     "spec": "50kV–500kV，分压比 1000:1，电容量 100–1000pF"},
    {"name": "局放仪与无局放耦合电容器", "name_en": "PD detector & coupling capacitor", "role": "检测试品局放量（pC），配滤波单元抑制背景干扰",
     "spec": "灵敏度 0.1pC，频带 20kHz–500kHz，可接计算机记录"},
    {"name": "外置无局放滤波器", "name_en": "External PD-free filter", "role": "滤除逆变器高频载波，电源输出更纯净，降低背景局放",
     "spec": "随机标配，LC 低通，插入损耗 ≥40dB@20kHz"},
    {"name": "水冷机组", "name_en": "Water chiller", "role": "为 150kW 以上水冷机型提供循环冷却",
     "spec": "5–30kW 制冷量，进出水 25±5℃，可室内/室外布置"},
]

DOWNLOADS = [
    {"name": "NHJF3 系列无局放变频电源 产品样本（PDF）", "desc": "8 个功率段选型表、电气原理图、参数总表", "size": "3.2 MB", "url": "/download/nhjf3-catalog.pdf", "note": "可索取"},
    {"name": "10kW 无局放变频电源 技术参数表", "desc": "NHJF3-10K 出厂检验参数与接线示意", "size": "0.6 MB", "url": "/download/nhjf3-10k-spec.pdf", "note": "可索取"},
    {"name": "无局放变频电源选型计算书模板", "desc": "输入试品电容、电压、频率，自动核算容量", "size": "0.4 MB", "url": "/download/sizing-sheet.xlsx", "note": "可索取"},
    {"name": "现场试验作业指导书（模板）", "desc": "变压器/电缆/GIS 试验步骤、安全措施与记录表", "size": "0.9 MB", "url": "/download/field-test-guide.pdf", "note": "可索取"},
    {"name": "询价技术协议模板", "desc": "订货参数、验收条件、质保与售后条款", "size": "0.3 MB", "url": "/download/tech-agreement.docx", "note": "可索取"},
    {"name": "配套设备清单（励磁变/电抗器/分压器/局放仪）", "desc": "整套串联谐振系统配置说明", "size": "1.1 MB", "url": "/download/accessory-list.pdf", "note": "可索取"},
]

ABOUT = {
    "intro": "济南能华机电设备有限公司位于济南市高新区，专业从事无局放变频电源、直流高压电源、变频电源及电力试验成套系统的研发、制造与技术服务。",
    "stats": [("10–300kW", "无局放变频电源功率覆盖"), ("≤10pC", "电源侧局放量保证值"), ("24h", "每台出厂满载老化"), ("8 个", "标准功率段 · 可并机扩容")],
    "sections": [
        ("公司简介", [
            "济南能华机电设备有限公司成立于济南高新区，聚焦电力试验电源与工业特种电源，产品包括无局放变频电源、串联谐振试验系统、直流高压发生器、励磁变压器、补偿电抗器等。",
            "公司客户覆盖变压器、互感器、电缆、开关柜制造企业，省级电力科学研究院、第三方检测中心与电力检修单位。",
        ]),
        ("制造与验收", [
            "整柜装配完成后进行绝缘耐压、功能联调与 24 小时连续老化；每台无局放变频电源在出厂前进行局放量实测，记录随货提供。",
            "关键器件（IGBT 模块、驱动板、主控板、触摸屏）采用品牌物料，批次可追溯。",
        ]),
        ("质量与服务", [
            "整机质保 12 个月，终身成本价维护；接到服务请求 24 小时内响应，必要时 48 小时内到达现场。",
            "售前提供容量核算书、配置清单与接线图；售中协助现场调试；售后提供备件与操作培训。",
        ]),
    ],
}
