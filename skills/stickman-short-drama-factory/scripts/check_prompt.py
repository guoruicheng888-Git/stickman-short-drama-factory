#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""纯血 2D 极简暗黑火柴人 30 秒短剧工厂 v3.2 自动闸门校验脚本
用法：
  python tools/check_prompt.py "prompts/0人_02c_xxx.txt"

校验原则：必须达到 FAIL 0 项、WARN 0 项 才允许交付并粘贴进豆包快速思考模式。
"""
import io
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ALLOWED_TEXT_COLORS = {"纯白", "冷白", "琥珀金", "炽烈红", "暖金", "正红", "冷灰"}

BANNED_CN_PRONOUNS = ["他", "她"]
PRONOUN_EXCEPTIONS = ["其他", "其它", "他们", "她们"]

RISK_WORDS = [
    "流血", "鲜血", "血滴", "血腥", "伤口", "断臂血肉", "自残", "铁钉穿腿",
    "淹没", "埋住", "埋在", "窒息", "喘不过", "挣扎", "掐", "翻倒", "昏迷", "晕倒"
]

BAD_FX = ["残影", "半透明分身", "重影", "拖尾人形", "分身"]

META_WORDS = [
    "保留原片", "原片形象", "参照原片", "参考原片", "按原视频",
    "按用户要求", "用户说", "备注：", "说明：", "注意：", "提示："
]

DOUBAO_TABLE_TRIGGERS = [
    "分镜", "确认表", "镜位", "第一幕", "第二幕", "第三幕", "第四幕",
    "参数清单", "待审核方案"
]

DRIFT_EXCLUSION_KEYWORDS = (
    "3D 立体", "3D立体", "肌肉", "空心霓虹管", "空心双线", "空心轮廓",
    "灯牌小人", "安全出口", "厕所", "写实神殿", "写实岩石", "五官",
    "头发", "衣服", "真实皮肤", "木偶", "写实真人", "盲盒",
    "圆润 3D 卡通", "圆润3D卡通", "涂鸦", "悬浮光环", "呼啦圈"
)

CAMERA_CATEGORIES_V3 = (
    ("构图/视角", r"三分法|并排平视|横版侧视|横向跟拍|横向推进"),
    ("缩放/拉镜", r"推近|拉高|俯视|拉远|放大|过肩|背后俯视|旋转切至"),
    ("动感震屏", r"震屏|微震|冲击波"),
    ("节奏转场", r"凌厉硬切|急速下压|匀速推进|平滑拉高|丝滑旋转"),
)


def fail(msgs, tag, detail):
    msgs.append(("FAIL", tag, detail))


def warn(msgs, tag, detail):
    msgs.append(("WARN", tag, detail))


def strip_negated_clauses(text, target_pattern):
    """移除以否定词开头的整段枚举子句（含顿号列举），避免把排偏禁令误判为正向毒词"""
    pattern = r"(?:绝不要|不要|严禁|不用|禁止|绝不|绝对无|非)[^，。；\n]*?(?:" + target_pattern + r")[^，。；\n]*"
    return re.sub(pattern, "", text)


def check_prompt_text(text, label=""):
    msgs = []

    # 1. 首尾强覆盖指令（压制豆包“视频生成参数确认 / 分镜确认表”）
    head = text[:220]
    tail = text[-220:]
    if "生成视频：现在立刻调用视频生成（Seedance 2.5）" not in head:
        fail(msgs, "首语强覆盖", "开头缺少「生成视频：现在立刻调用视频生成（Seedance 2.5）」强覆盖指令")
    if "不要列参数表" not in head or "不要输出分镜确认表" not in head:
        fail(msgs, "首语防确认", "开头缺少「不要列参数表 / 不要输出分镜确认表」防确认句")
    if "现在直接调用 Seedance 2.5，立即生成完整30秒视频" not in tail:
        fail(msgs, "尾语强覆盖", "结尾缺少「现在直接调用 Seedance 2.5，立即生成完整30秒视频」强覆盖指令")
    if "不要询问是否确认" not in tail:
        fail(msgs, "尾语防确认", "结尾缺少「不要询问是否确认」防确认句")

    # 2. 零分镜排版信号与激活词（正文去除首尾指令行检查）
    lines_all = [ln for ln in text.strip().splitlines() if ln.strip()]
    body_only = "\n".join(lines_all[1:-1]) if len(lines_all) >= 3 else text
    if re.search(r"(?m)^##\s+", text):
        fail(msgs, "弹表风险", "出现 ## 二级标题，必须纯自然段撰写")
    if re.search(r"【[^】]+】", text):
        fail(msgs, "弹表风险", "出现【标签】结构，必须纯自然段撰写")
    if re.search(r"(?m)^\d+[–\-]?\d*｜\d+(?:\.\d+)?–", text):
        fail(msgs, "弹表风险", "出现编号时间码（1｜0.0–），必须纯自然段撰写")
    if re.search(r"角色[1234]", text):
        fail(msgs, "弹表风险", "出现剧本代号「角色1/2/3/4」，请改用外号（如纯白火柴人）")
    for w in DOUBAO_TABLE_TRIGGERS:
        if w in body_only:
            fail(msgs, "弹表激活词", "正文出现易触发豆包确认流程的词「%s」" % w)

    # 3. 黄金篇幅 1400–2400 字符（硬上限 3000）
    n_chars = len(text)
    if n_chars > 3000:
        fail(msgs, "篇幅超限", "全文 %d 字符，超过硬上限 3000" % n_chars)
    elif n_chars > 2400:
        warn(msgs, "篇幅偏长", "全文 %d 字符，略高于推荐区间 1400–2400" % n_chars)
    elif n_chars < 1000:
        fail(msgs, "篇幅过短", "全文仅 %d 字符，信息量不足" % n_chars)
    elif n_chars < 1400:
        warn(msgs, "篇幅偏短", "全文 %d 字符，略低于推荐区间 1400–2400" % n_chars)

    # 4. 规格与 v3.0 纯血 2D 矢量 + 纯白实心单线条火柴人硬锁
    if "9:16" not in text or "30 秒" not in text:
        fail(msgs, "规格缺失", "缺少「9:16」或「30 秒」画幅时长声明")
    if "火柴人" not in text:
        fail(msgs, "画风缺失", "缺少核心主体「火柴人」声明")
    if not (("2D" in text or "二维" in text) and ("扁平" in text or "矢量" in text)):
        fail(msgs, "纯血2D锁", "缺少「2D/二维 + 扁平/矢量」纯血 2D 维度锚点（易跑偏成 3D 肌肉人）")
    if not any(k in text for k in ("纯白实心", "实心纯白")) or not any(k in text for k in ("单线条", "圆润线条", "胶囊圆角")):
        fail(msgs, "白线实心锁", "缺少「纯白实心」或「单线条/圆润线条/胶囊圆角」造型硬锁")
    if not any(k in text for k in ("路灯光晕", "光晕", "泛光")):
        fail(msgs, "暗夜光晕", "缺少「路灯光晕/光晕/泛光」高级暗黑氛围锚点")
    if not re.search(r"雨丝|大雨|暴雨|暴风雪|雪粒|烟尘", text):
        fail(msgs, "天气粒子", "缺少天气或地面粒子描述（雨丝/暴雨/暴风雪/雪粒/烟尘）")
    if not re.search(r"震屏|微震|冲击波", text):
        fail(msgs, "动感冲击", "缺少 2D 动感冲击描述（震屏/微震/冲击波）")
    if not any(k in text for k in ("无面", "无五官", "绝对无眼睛", "完全无五官")):
        fail(msgs, "无面硬锁", "缺少「无面/无五官」硬锁（火柴人极易长出诡异五官）")

    if re.search(r"人群|群体", body_only):
        if not ("无笑脸" in text or re.search(r"所有火柴人[^。]*?无面", text)):
            warn(msgs, "背景无笑脸", "出现背景冷灰人群/群体时，需显式声明「无笑脸」或「所有火柴人一律纯圆无面」，防止人群长出笑脸五官")

    excl_hits = sum(1 for k in DRIFT_EXCLUSION_KEYWORDS if k in text)
    if excl_hits < 5:
        fail(msgs, "画风排偏", "显式排偏关键词仅命中 %d 项，v3.0 至少需排除 5 项易跑偏特征" % excl_hits)

    # 剥离否定子句后封杀 v1(空心霓虹/呼啦圈) 与 v2(2.5D/神殿/侧逆光 3D 肌肉人) 毒词
    v12_scan = strip_negated_clauses(text, r"2\.5D|霓虹|轮廓|光环|呼啦圈|分屏|灯牌|图标|神殿|体积光|侧逆光")
    bad_v12 = re.search(
        r"2\.5D|外圈环绕.{0,12}霓虹|空心.{0,8}轮廓|重力光环|悬浮光环|能量光环|发光光环|呼啦圈|破败黑曜石神殿|丁达尔体积光|侧逆光",
        v12_scan
    )
    if bad_v12:
        fail(msgs, "v1v2废案毒词", "正文正向出现了易跑偏回灯牌小人或3D肌肉人的词「%s」" % bad_v12.group(0))

    # 禁止正向要求浮夸超英烟花/传送门特效
    fx_over_scan = strip_negated_clauses(text, r"烟花|传送门")
    if re.search(r"炸成烟花|漫天烟花|传送门瞬切|白色竖直传送门", fx_over_scan):
        warn(msgs, "浮夸特效", "正文出现了浮夸超英特效词（炸成烟花/传送门），v3.2 建议改为真实克制的肢体停顿与互动回应")

    # 禁止正向要求无意义杂乱分屏
    split_scan = strip_negated_clauses(text, r"分屏|多格")
    if re.search(r"多格\s*UI\s*分屏|UI\s*分屏", split_scan):
        fail(msgs, "禁UI分屏", "正文正向要求了 UI 多格分屏")

    # 5. 原博主双线运镜密度 + 禁开场站桩 + 初始完好状态 + 顶部大字防遮挡 + 禁黑屏
    cam_hits = [name for name, pat in CAMERA_CATEGORIES_V3 if re.search(pat, body_only)]
    if len(cam_hits) < 2:
        fail(msgs, "运镜单调", "v3.0 标志运镜/动效仅命中 %d 类（%s），至少需命中 2 类" % (
            len(cam_hits), "、".join(cam_hits) if cam_hits else "无"
        ))

    pose_scan = strip_negated_clauses(body_only, r"并排站立|立正站好|一动不动地站|站桩")
    bad_pose = re.search(r"并排站立|立正站好|一动不动地站", pose_scan)
    if bad_pose:
        fail(msgs, "开场站桩", "正文出现静态站桩词「%s」，第0秒必须直接动作切入" % bad_pose.group(0))

    if "DAY 1" in text and "裂纹" in text:
        if not any(k in text for k in ("完好无裂纹", "无任何裂纹", "毫无裂纹", "干净完好")):
            warn(msgs, "初始状态", "DAY 1 开局需显式声明全员「完好无裂纹/干净完好」，避免提前剧透削弱反差")

    if "顶部" not in text or not any(k in text for k in ("淡出", "消失")):
        fail(msgs, "大字遮挡", "必须显式写明阶段大字位于「顶部」安全区且闪现后「淡出/消失」，防止遮挡画面中央动作")

    if "第0秒" not in text and "第 0 秒" not in text:
        warn(msgs, "开场速度", "建议显式写明「第0秒……」锁死前 1.5 秒停留率")
    if "定格" not in text:
        fail(msgs, "收尾缺失", "缺少「定格」收尾动作")
    black_scan = strip_negated_clauses(text, r"黑屏|黑幕")
    if re.search(r"硬切黑屏|切黑屏|黑屏结束|黑幕|黑屏", black_scan):
        fail(msgs, "结尾禁黑屏", "严禁结尾切黑屏/黑幕，请改为在希望光晕画面上自然定格直接结束")

    # 6. 0 口播 + 0 背景音乐 + 纯环境重击音效
    if not any(k in text for k in ("无对白", "无配音", "无人声", "无口播")):
        fail(msgs, "零口播锁", "缺少「无对白/无配音/无口播」声明（易触发 AI 乱配杂乱人声）")
    if "无旁白" not in text or "无背景音乐" not in text:
        fail(msgs, "净轨声明", "缺少「无旁白」或「无背景音乐」声明（会与 YouTube 上传页所配 Phonk 冲突）")
    sfx_hits = re.findall(r"“[^”]{1,6}”", text)
    if len(sfx_hits) < 3:
        fail(msgs, "音效不足", "拟声重击/环境音效仅找到 %d 处，至少需 3 处" % len(sfx_hits))

    # 7. 画面直出极简英文大字清单校验
    en_items = re.findall(
        r"(?:^|[：、\n])\s*([A-Z0-9][A-Z0-9 ]*)（(纯白|冷白|琥珀金|炽烈红|暖金|正红|冷灰)）",
        text
    )
    en_texts = [s.strip() for s, _ in en_items]
    en_colors = [c for _, c in en_items]
    total_words = sum(len(s.split()) for s in en_texts)

    if len(en_texts) == 0:
        fail(msgs, "大字清单", "文末未解析到 `ENGLISH TEXT（颜色）` 画面直出英文大字清单")
    else:
        if len(en_texts) < 6 or len(en_texts) > 16:
            fail(msgs, "大字组数", "画面大字共 %d 组，v3.1 应控制在 6–16 组以兼顾故事密度与渲染稳度" % len(en_texts))
        if total_words > 38:
            fail(msgs, "大字词数", "画面大字总计 %d 词，超过零剪辑稳出上限 38 词" % total_words)

        first_pos = text.find(en_texts[0] + "（")
        narrative_part = text[:first_pos] if first_pos > 0 else text
        for idx, (phrase, col) in enumerate(zip(en_texts, en_colors), 1):
            wc = len(phrase.split())
            if wc > 5:
                fail(msgs, "单组过长", "第 %d 组大字「%s」共 %d 词（上限 5 词，推荐 ≤4 词）" % (idx, phrase, wc))
            elif wc > 4:
                warn(msgs, "单组偏长", "第 %d 组大字「%s」共 %d 词（推荐 ≤4 词提升拼写准确率）" % (idx, phrase, wc))
            if col not in ALLOWED_TEXT_COLORS:
                fail(msgs, "大字配色", "第 %d 组大字颜色「%s」不在规范色典内" % (idx, col))
            if phrase not in narrative_part:
                fail(msgs, "大字对齐", "第 %d 组大字「%s」未出现在前文剧情对应节点中" % (idx, phrase))

    # 8. 通用合规与防错校验
    if re.search(r"[A-Za-z]'[A-Za-z]", text):
        bad_apos = re.findall(r"[A-Za-z]+'[A-Za-z]+", text)
        fail(msgs, "缩写撇号", "出现英文缩写/撇号：%s（请全部展开无撇号）" % ",".join(set(bad_apos)))

    kelvin = re.findall(r"\b[2-7]\d{3}K\b", text)
    if kelvin:
        fail(msgs, "冗余参数", "出现色温参数 %s，禁止写色温" % ",".join(set(kelvin)))
    lens = re.findall(r"\b(?:1[468]|2[048]|35|50|85)mm\b", text)
    if lens:
        fail(msgs, "冗余参数", "出现焦段参数 %s，禁止写镜头焦段" % ",".join(set(lens)))
    if re.search(r"厘米|\bcm\b", text, re.I):
        warn(msgs, "冗余参数", "出现厘米/cm 具体数值，建议改为直观视觉比例描述")

    scan_pron = text
    for exc in PRONOUN_EXCEPTIONS:
        scan_pron = scan_pron.replace(exc, "")
    for p in BANNED_CN_PRONOUNS:
        if p in scan_pron:
            idx = scan_pron.find(p)
            ctx = scan_pron[max(0, idx - 10):idx + 12].replace("\n", " ")
            fail(msgs, "模糊代词", "正文出现「%s」（易造成火柴人指代混淆），请改用位置/角色称谓：%s" % (p, ctx))

    for w in RISK_WORDS:
        if w in text:
            fail(msgs, "过审风控", "出现双端高风险词「%s」，请改用猩红能量裂纹/火花粒子等合规表达" % w)

    scan_fx = text.replace("区分身份", "")
    for w in BAD_FX:
        if w in scan_fx:
            fail(msgs, "禁用手法", "出现旧手法词「%s」" % w)

    for w in META_WORDS:
        if w in text:
            fail(msgs, "说明词", "出现工作说明词「%s」" % w)

    nf = sum(1 for m in msgs if m[0] == "FAIL")
    nw = sum(1 for m in msgs if m[0] == "WARN")

    print("模式：纯血 2D 极简暗黑火柴人 v3.2 · 豆包 Seedance 2.5 强直出自动校验")
    if label:
        print("文件：%s" % label)
    print("字符数：%d（推荐 1400–2400，上限 3000）｜运镜/动效：%d 类｜英文大字：%d 组 / %d 词｜物理音效：%d 处" % (
        n_chars, len(cam_hits), len(en_texts), total_words, len(sfx_hits)
    ))
    for lvl, tag, detail in msgs:
        print("[%s] %-10s %s" % (lvl, tag, detail))
    print("—" * 52)
    print("结果：%s（FAIL %d 项，WARN %d 项）" % ("通过" if (nf == 0 and nw == 0) else "未通过", nf, nw))
    return 0 if (nf == 0 and nw == 0) else 1


def main():
    if len(sys.argv) < 2:
        print("用法: python tools/check_prompt.py <提示词文件>")
        return 2
    path = sys.argv[1]
    text = io.open(path, encoding="utf-8-sig").read()
    return check_prompt_text(text, label=path)


if __name__ == "__main__":
    sys.exit(main())
