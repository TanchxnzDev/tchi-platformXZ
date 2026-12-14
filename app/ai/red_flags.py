"""
ตัวตรวจอาการฉุกเฉิน (red flag) ชุดเดียวของทั้งระบบ: เว็บ พอร์ทัลคนไข้ และ LINE

- ทำงานด้วยกฎตายตัว ไม่เรียก LLM จึงตอบได้ทันทีแม้ AI ล่ม
- ข้อความตอบเป็นข้อความคงที่ แพทย์ตรวจและแก้ได้ที่ RULES ในไฟล์นี้
- ถ้าไม่แน่ใจให้เตือนไว้ก่อน: การเตือนเกินดีกว่าพลาดเคสฉุกเฉิน

สถานะเนื้อหา: ฉบับร่าง รอแพทย์ผู้รับผิดชอบอนุมัติ

คัดลอกจาก D:\\TSPIN ai_service/red_flags.py (2026-12-14) + เพิ่มกฎ acute_abdomen, คำอ่อนแรงที่ระบุข้าง (_WEAKNESS_TERMS), detect_answer
แก้คำหรือข้อความที่นี่แล้ว ควรแก้ที่ TSPIN ด้วยให้ตรงกัน
"""

import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

CONTENT_STATUS = "draft-pending-physician-approval"
RECENT_MESSAGE_LIMIT = 5

# คำปฏิเสธต้องติดกับคำอาการเท่านั้น ประโยคอย่าง "นอนไม่หลับ แน่นหน้าอก" จึงยังเป็นฉุกเฉิน
_NEGATIONS = ('ไม่มีอาการ', 'ไม่ได้มีอาการ', 'ไม่เคยมี', 'ไม่เคย', 'ไม่มี', 'ปฏิเสธอาการ', 'ปฏิเสธ', 'ไม่')
# คำปฏิเสธภาษาอังกฤษต้องเป็นคำเต็มที่อยู่ติดหน้าคำอาการ เช่น "no chest pain", "without fever"
_EN_NEGATION = re.compile(
    r"(?:^|[^a-z'’])(?:no|not|without|denies|denied|never had|don['’]?t have|do not have|haven['’]?t had|no more)\s*$"
)
_STANDALONE_SEIZURE = re.compile(r'(?:^|\s)ชัก(?:\s|$)')


@dataclass(frozen=True)
class Rule:
    rule_id: str
    title: str
    cause: str
    risk: str
    while_waiting: str
    terms: Tuple[str, ...] = ()
    # อาการสองกลุ่มที่เกิดร่วมกันจึงถือว่าฉุกเฉิน อาจมาคนละข้อความในบทสนทนาเดียวกันได้
    combos: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = ()
    # คำภาษาอังกฤษสำหรับชาวต่างชาติ ตรวจเสมอไม่ว่าหน้าเว็บจะเลือกภาษาใด
    en_terms: Tuple[str, ...] = ()
    en_combos: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class RedFlagHit:
    rule: Rule
    terms: Tuple[str, ...]
    rule_ids: Tuple[str, ...]

    @property
    def rule_id(self) -> str:
        return self.rule.rule_id


# อ่อนแรงข้างเดียวเป็นสัญญาณสำคัญของหลอดเลือดสมอง คนไข้มักพิมพ์ข้างไว้ตรงกลาง เช่น "ขาซ้ายอ่อนแรง"
_WEAK = ('อ่อนแรง', 'ไม่มีแรง')
_LIMB_SIDES = ('', 'ซ้าย', 'ขวา', 'ข้างซ้าย', 'ข้างขวา', 'ด้านซ้าย', 'ด้านขวา', 'ข้างเดียว', 'ข้างหนึ่ง', 'ทั้งสองข้าง', 'สองข้าง')
_WEAKNESS_TERMS = (
    tuple(limb + side + weak for limb in ('แขน', 'ขา', 'มือ') for side in _LIMB_SIDES for weak in _WEAK)
    + tuple(side + weak for side in ('ครึ่งซีก', 'ซีกซ้าย', 'ซีกขวา', 'ข้างซ้าย', 'ข้างขวา', 'ข้างเดียว') for weak in _WEAK)
    + ('อ่อนแรงข้าง', 'อ่อนแรงซีก', 'อ่อนแรงครึ่งซีก', 'ไม่มีแรงข้าง', 'ชาซีก')
)

# เรียงตามลำดับที่ต้องบอกก่อน ถ้าเข้าหลายกฎจะใช้ข้อความของกฎแรก
RULES: Tuple[Rule, ...] = (
    Rule(
        'unresponsive', 'หมดสติหรือไม่หายใจ',
        'ภาวะหัวใจหยุดเต้น ระบบหายใจล้มเหลว หรือความผิดปกติรุนแรงของสมอง',
        'สมองและอวัยวะสำคัญอาจเสียหายถาวรหรือเสียชีวิตได้ภายในไม่กี่นาที',
        'ถ้าไม่ตอบสนองและไม่หายใจ ให้กดหน้าอกตามคำแนะนำของเจ้าหน้าที่ 1669 ถ้ายังหายใจให้นอนตะแคง และห้ามป้อนอาหารหรือน้ำ',
        terms=('หมดสติ', 'ไม่รู้สึกตัว', 'ไม่ตอบสนอง', 'ไม่หายใจ', 'หัวใจหยุดเต้น'),
        en_terms=('unconscious', 'passed out', 'not breathing', 'stopped breathing', 'unresponsive', 'not responding',
                  'cardiac arrest', 'collapsed'),
    ),
    Rule(
        'cardiac', 'อาจเป็นภาวะหัวใจเฉียบพลัน',
        'กล้ามเนื้อหัวใจขาดเลือดเฉียบพลัน',
        'อาจทำให้หัวใจเต้นผิดจังหวะรุนแรง หัวใจหยุดเต้น หรือเสียชีวิตได้',
        'นั่งพัก ไม่ออกแรง และไม่ควรขับรถไปเอง',
        terms=('แน่นหน้าอก', 'เจ็บหน้าอก', 'ปวดหน้าอก', 'แน่นอก', 'เจ็บอก'),
        combos=((
            ('ร้าวแขน', 'ร้าวไปแขน', 'ร้าวไปที่แขน', 'ร้าวกราม', 'ร้าวไปกราม', 'ร้าวไปที่กราม'),
            ('เหงื่อแตก', 'เหงื่อออกมาก', 'เหงื่อท่วม', 'ใจสั่น', 'หน้ามืด', 'คลื่นไส้'),
        ),),
        en_terms=('chest pain', 'chest pains', 'pain in my chest', 'pain in the chest', 'chest tightness', 'tight chest',
                  'chest pressure', 'crushing chest', 'heart attack'),
        en_combos=((
            ('radiating to my arm', 'radiating to the arm', 'radiates to my arm', 'spreading to my arm', 'left arm pain',
             'radiating to my jaw', 'radiates to my jaw', 'jaw pain'),
            ('sweating', 'cold sweat', 'palpitations', 'lightheaded', 'fainting', 'nausea'),
        ),),
    ),
    Rule(
        'stroke', 'อาจเป็นโรคหลอดเลือดสมอง',
        'โรคหลอดเลือดสมองตีบ แตก หรือเลือดออกในสมอง',
        'เนื้อสมองอาจตายเพิ่มทุกนาที ทำให้อัมพาต พูดไม่ได้ หรือเสียชีวิต',
        'จดเวลาที่เริ่มมีอาการ ไม่ขับรถไปเอง และงดอาหาร น้ำ และยาทุกชนิดจนกว่าจะพบแพทย์',
        terms=('ปากเบี้ยว', 'หน้าเบี้ยว', 'พูดไม่ชัด', 'พูดไม่ได้', 'ลิ้นแข็ง', 'ชาครึ่งซีก', 'ปวดหัวรุนแรงที่สุด', 'ปวดหัวรุนแรงทันที',
               'ปวดศีรษะรุนแรงที่สุด', 'ปวดศีรษะรุนแรงทันที') + _WEAKNESS_TERMS,
        en_terms=('face drooping', 'facial droop', 'drooping face', 'slurred speech', "can't speak", 'cannot speak',
                  'unable to speak', 'weakness on one side', 'one side of my body', 'numbness on one side',
                  'sudden weakness', 'worst headache', 'sudden severe headache', 'stroke'),
    ),
    Rule(
        'seizure', 'อาการชัก',
        'ความผิดปกติเฉียบพลันของสมอง น้ำตาลในเลือดผิดปกติ หรือการติดเชื้อในสมอง',
        'ถ้าชักนานหรือชักซ้ำ สมองอาจขาดออกซิเจนและเป็นอันตรายถึงชีวิต',
        'จัดให้นอนตะแคงในที่ปลอดภัย ห้ามเอาสิ่งของใส่ปาก และจับเวลาที่ชัก',
        terms=('ชักเกร็ง', 'ชักกระตุก', 'อาการชัก', 'กำลังชัก', 'ชักไม่หยุด', 'ลูกชัก'),
        en_terms=('seizure', 'seizures', 'convulsion', 'convulsions', 'convulsing', 'fitting'),
    ),
    Rule(
        'breathing', 'หายใจลำบากรุนแรง',
        'หอบหืดกำเริบรุนแรง หัวใจล้มเหลวเฉียบพลัน ลิ่มเลือดอุดปอด หรือการหายใจล้มเหลว',
        'ร่างกายอาจขาดออกซิเจนและหยุดหายใจได้',
        'นั่งตัวตรง คลายเสื้อผ้าให้หลวม และไม่ออกแรง',
        terms=('หายใจไม่ออก', 'หายใจลำบาก', 'หายใจไม่ทัน', 'หอบเหนื่อยมาก', 'ปากเขียว', 'ริมฝีปากเขียว'),
        en_terms=("can't breathe", 'cannot breathe', 'difficulty breathing', 'hard to breathe', 'struggling to breathe',
                  'severe shortness of breath', 'gasping for air', 'blue lips', 'lips turning blue'),
    ),
    Rule(
        'anaphylaxis', 'อาจแพ้รุนแรง',
        'ภาวะแพ้รุนแรงทั้งร่างกาย (anaphylaxis)',
        'ทางเดินหายใจอาจบวมปิด ความดันตก และเสียชีวิตได้อย่างรวดเร็ว',
        'หยุดสิ่งที่สงสัยว่าแพ้ทันที ถ้ามีปากกาอะดรีนาลีนที่แพทย์สั่งไว้ให้ใช้ตามที่แพทย์สั่ง',
        terms=('แพ้ยารุนแรง', 'แพ้รุนแรง', 'ลิ้นบวม', 'ปากบวม'),
        combos=((
            ('แพ้', 'ผื่น', 'ลมพิษ'),
            ('แน่นคอ', 'หายใจติดขัด', 'หน้ามืด', 'เป็นลม'),
        ),),
        en_terms=('anaphylaxis', 'anaphylactic', 'severe allergic reaction', 'tongue swelling', 'swollen tongue',
                  'swollen lips', 'throat swelling', 'throat closing'),
        en_combos=((
            ('allergic', 'allergy', 'rash', 'hives'),
            ('tight throat', 'throat tight', 'trouble breathing', 'dizzy', 'fainting'),
        ),),
    ),
    Rule(
        'bleeding', 'เลือดออกรุนแรง',
        'เลือดออกในทางเดินอาหารหรือทางเดินหายใจ',
        'อาจเสียเลือดมากจนช็อกและเป็นอันตรายถึงชีวิต',
        'งดอาหารและน้ำ ถ้ามีแผลให้กดห้ามเลือดไว้ และเก็บข้อมูลยาที่ใช้อยู่ไปด้วย',
        terms=('ไอเป็นเลือด', 'อาเจียนเป็นเลือด', 'อ้วกเป็นเลือด', 'ถ่ายเป็นเลือด', 'ถ่ายดำ', 'อุจจาระดำ',
               'เลือดออกไม่หยุด'),
        en_terms=('coughing blood', 'coughing up blood', 'vomiting blood', 'throwing up blood', 'blood in stool',
                  'bloody stool', 'black stool', 'black tarry stool', "bleeding won't stop", 'bleeding that will not stop',
                  'heavy bleeding'),
    ),
    Rule(
        'acute_abdomen', 'ปวดท้องที่ต้องรีบตรวจ',
        'ภาวะฉุกเฉินในช่องท้อง',
        'อาจลุกลามรุนแรงได้ภายในไม่กี่ชั่วโมง',
        'งดอาหาร น้ำ และยาแก้ปวดจนกว่าจะพบแพทย์',
        terms=('ท้องแข็งเกร็ง', 'ปวดท้องรุนแรง'),
        combos=((
            ('ปวดท้องขวาล่าง', 'ปวดท้องด้านขวาล่าง', 'ปวดท้องข้างขวา', 'ปวดท้องด้านขวา', 'ปวดท้องน้อยขวา',
             'ปวดท้องน้อยข้างขวา', 'ปวดท้องน้อยด้านขวา'),
            ('มีไข้', 'เป็นไข้', 'ตัวร้อน', 'อาเจียน', 'คลื่นไส้'),
        ),),
        en_terms=('severe abdominal pain', 'severe stomach pain'),
    ),
    Rule(
        'self_harm', 'ความปลอดภัยของคุณสำคัญที่สุด',
        '', '',
        'ถ้าเป็นไปได้ อยู่กับคนที่ไว้ใจและเอาสิ่งที่อาจทำร้ายตัวเองออกห่าง คุยกับสายด่วนสุขภาพจิต 1323 ได้ตลอด 24 ชั่วโมง',
        terms=('ฆ่าตัวตาย', 'อยากตาย', 'ไม่อยากมีชีวิต', 'ทำร้ายตัวเอง', 'จบชีวิต'),
        en_terms=('suicide', 'suicidal', 'kill myself', 'want to die', 'end my life', 'hurt myself', 'self harm',
                  'self-harm'),
    ),
    Rule(
        'poisoning', 'อาจได้รับยาเกินขนาดหรือสารพิษ',
        'ภาวะได้รับยาเกินขนาดหรือสารพิษ',
        'อาจทำลายตับ ไต สมอง หรือระบบหายใจ แม้ตอนนี้ยังไม่มีอาการ',
        'เก็บขวดหรือซองยาไปด้วย และห้ามทำให้อาเจียนเอง',
        terms=('กินยาเกินขนาด', 'กินยาเกิน', 'กินยาฆ่าแมลง', 'ดื่มยาฆ่าแมลง', 'กินยาฆ่าหญ้า', 'ดื่มยาฆ่าหญ้า',
               'กินสารพิษ'),
        en_terms=('overdose', 'overdosed', 'took too many pills', 'swallowed poison', 'poisoned', 'pesticide',
                  'drank bleach'),
    ),
    Rule(
        'general', 'อาจเป็นภาวะฉุกเฉิน',
        'ภาวะเจ็บป่วยฉุกเฉิน',
        'อาจเป็นอันตรายหากรอดูอาการ',
        'อย่าอยู่คนเดียว และไม่ควรขับรถไปเอง',
        terms=('ฉุกเฉิน',),
        en_terms=('emergency',),
    ),
)


def _pattern(term: str) -> 're.Pattern[str]':
    if re.search(r'[a-z]', term):
        # อังกฤษ: ต้องเป็นคำเต็ม เว้นวรรคกี่ช่องก็ได้ และรับ ' หรือ ’ ในคำอย่าง can't
        words = [re.escape(word).replace("'", "['’]?") for word in term.split()]
        return re.compile(r'(?<![a-z])' + r'\s+'.join(words) + r'(?![a-z])')
    # คนไทยอาจเว้นวรรคกลางคำ เช่น "แน่น หน้าอก"
    return re.compile(r'\s*'.join(re.escape(ch) for ch in term))


def _all_terms(rule: 'Rule') -> Tuple[str, ...]:
    return rule.terms + rule.en_terms


def _all_combos(rule: 'Rule'):
    return rule.combos + rule.en_combos


_PATTERNS = {term: _pattern(term) for rule in RULES for term in _all_terms(rule)}
_PATTERNS.update({
    term: _pattern(term)
    for rule in RULES for pair in _all_combos(rule) for group in pair for term in group
})


def _normalize(text: str) -> str:
    return re.sub(r'[​-‍﻿]', '', str(text or '')).lower().strip()


def _is_negated(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 16):start]
    if _EN_NEGATION.search(before):
        return True
    if before.endswith('ไม่หาย'):
        return False
    if before.endswith('หาย') and text[end:end + 8].lstrip().startswith('แล้ว'):
        return True
    # "ไม่มีแขนขาอ่อนแรง" จับคำว่า "ขาอ่อนแรง" ได้ด้วย ต้องมองข้าม "แขน" ไปถึงคำปฏิเสธ
    return before.removesuffix('แขน').endswith(_NEGATIONS)


def _found(text: str, terms: Iterable[str]) -> List[str]:
    hits = []
    for term in terms:
        for match in _PATTERNS[term].finditer(text):
            if not _is_negated(text, match.start(), match.end()):
                hits.append(term)
                break
    return hits


def _rule_hits(rule: Rule, latest: str, recent_blob: str) -> List[str]:
    hits = _found(latest, _all_terms(rule))
    if rule.rule_id == 'seizure' and _STANDALONE_SEIZURE.search(latest):
        hits.append('ชัก')
    for first, second in _all_combos(rule):
        latest_first, latest_second = _found(latest, first), _found(latest, second)
        # ต้องมีอาการใหม่ในข้อความล่าสุด ไม่อย่างนั้นทุกข้อความหลังจากนี้จะถูกเตือนซ้ำตลอด
        if not (latest_first or latest_second):
            continue
        pool = f"{recent_blob}\n{latest}"
        all_first, all_second = _found(pool, first), _found(pool, second)
        if all_first and all_second:
            hits.extend(all_first + all_second)
    return list(dict.fromkeys(hits))


def detect(text: str, recent: Sequence[str] = ()) -> Optional[RedFlagHit]:
    """ตรวจข้อความล่าสุด โดยใช้ข้อความก่อนหน้าของผู้ป่วยเฉพาะกฎที่ต้องดูอาการร่วมกัน"""
    latest = _normalize(text)
    if not latest:
        return None
    recent_blob = "\n".join(_normalize(item) for item in list(recent)[-RECENT_MESSAGE_LIMIT:])
    matched = [(rule, _rule_hits(rule, latest, recent_blob)) for rule in RULES]
    matched = [(rule, terms) for rule, terms in matched if terms]
    if not matched:
        return None
    all_terms = tuple(dict.fromkeys(term for _, terms in matched for term in terms))
    return RedFlagHit(rule=matched[0][0], terms=all_terms, rule_ids=tuple(rule.rule_id for rule, _ in matched))


# คำตอบสั้น ๆ ของคำถามอาการร่วม เช่น "อ่อนแรงค่ะ" — ลำพังกว้างเกินไป ใช้เฉพาะตอนเพิ่งถามเท่านั้น
_ANSWER_TERMS = (
    ('stroke', ('อ่อนแรง', 'ไม่มีแรง')),
    ('breathing', ('หายใจ', 'หอบ')),
)
_ANSWER_PATTERNS = {term: _pattern(term) for _, terms in _ANSWER_TERMS for term in terms}


def detect_answer(text: str) -> Optional[RedFlagHit]:
    """ตรวจคำตอบที่ตามหลังคำถามอาการร่วม (prompts.DANGER_QUESTION)"""
    latest = _normalize(text)
    for rule_id, terms in _ANSWER_TERMS:
        for term in terms:
            for match in _ANSWER_PATTERNS[term].finditer(latest):
                if _is_negated(latest, match.start(), match.end()) or latest[match.end():].startswith(('ปกติ', 'ได้ปกติ', 'สะดวก')):
                    continue
                rule = next(r for r in RULES if r.rule_id == rule_id)
                return RedFlagHit(rule=rule, terms=(term,), rule_ids=(rule_id,))
    return None


# ข้อความภาษาอังกฤษของแต่ละกฎ: (หัวข้อ, โรคที่อาจเกี่ยวข้อง, ความเสี่ยง, สิ่งที่ทำระหว่างรอ) แปลจากฉบับไทยที่รอแพทย์อนุมัติ
EN_TEXT = {
    'unresponsive': ('Unconscious or not breathing',
                     'cardiac arrest, respiratory failure or a serious brain problem',
                     'the brain and vital organs can be permanently damaged, or death can occur, within minutes',
                     'if the person does not respond and is not breathing, start chest compressions as the 1669 '
                     'operator instructs; if they are breathing, lay them on their side and give no food or water'),
    'cardiac': ('Possible acute heart problem', 'a heart attack (acute lack of blood flow to the heart muscle)',
                'it can cause a dangerous heart rhythm, cardiac arrest or death',
                'sit and rest, avoid any exertion, and do not drive yourself'),
    'stroke': ('Possible stroke', 'a stroke (a blocked or burst blood vessel, or bleeding in the brain)',
               'brain tissue can die every minute, causing paralysis, loss of speech or death',
               'note the time the symptoms started, do not drive yourself, and take no food, drink or medicine '
               'until a doctor sees you'),
    'seizure': ('Seizure', 'a sudden brain disturbance, abnormal blood sugar or a brain infection',
                'a long or repeated seizure can starve the brain of oxygen and be life-threatening',
                'lay the person on their side somewhere safe, put nothing in their mouth, and time the seizure'),
    'breathing': ('Severe difficulty breathing',
                  'a severe asthma attack, acute heart failure, a blood clot in the lung or respiratory failure',
                  'the body can run out of oxygen and breathing can stop',
                  'sit upright, loosen tight clothing, and avoid exertion'),
    'anaphylaxis': ('Possible severe allergic reaction', 'a severe whole-body allergic reaction (anaphylaxis)',
                    'the airway can swell shut and blood pressure can drop, which can be fatal very quickly',
                    'stop whatever you may be reacting to; if a doctor prescribed you an adrenaline pen, '
                    'use it as instructed'),
    'bleeding': ('Severe bleeding', 'bleeding in the digestive tract or airways',
                 'heavy blood loss can lead to shock and be life-threatening',
                 'take no food or water, press on any wound to stop bleeding, and bring a list of your medicines'),
    'acute_abdomen': ('Abdominal pain that needs urgent care', 'an emergency inside the abdomen',
                      'it can become severe within hours',
                      'take no food, drink or painkillers until a doctor sees you'),
    'self_harm': ('Your safety matters most', '', '',
                  'if you can, stay with someone you trust and move anything you could hurt yourself with out of '
                  'reach. Thailand\'s mental health hotline 1323 is open 24 hours (mainly in Thai)'),
    'poisoning': ('Possible overdose or poisoning', 'an overdose of medicine or poisoning',
                  'it can damage the liver, kidneys, brain or breathing even if you feel fine now',
                  'bring the medicine bottle or packet with you, and do not make yourself vomit'),
    'general': ('Possible emergency', 'a medical emergency', 'waiting to see how it goes may be dangerous',
                'do not stay alone, and do not drive yourself'),
}

_THAI_CHARS = re.compile(r'[\u0E00-\u0E7F]')
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’]+")
# ตัวย่อผลแล็บและหน่วยที่คนไทยพิมพ์ปนบ่อย ไม่นับเป็นหลักฐานว่าผู้ใช้คุยภาษาอังกฤษ
_LAB_WORDS = {'mg', 'dl', 'mmol', 'mol', 'ml', 'fbs', 'fpg', 'hba1c', 'hba', 'ldl', 'hdl', 'tg', 'crp', 'hs', 'il',
              'homa', 'ir', 'insulin', 'bp', 'bmi', 'ok'}


def reply_language(text: str, ui_language: str = 'th') -> str:
    """ตอบภาษาเดียวกับที่ผู้ใช้พิมพ์ ถ้าแยกไม่ได้ (เช่น "FBS 156" หรือตัวเลขล้วน) ใช้ภาษาของหน้าเว็บ"""
    value = str(text or '')
    if _THAI_CHARS.search(value):
        return 'th'
    words = [w for w in _LATIN_WORD.findall(value) if not w.isupper() and w.lower() not in _LAB_WORDS]
    if len(words) >= 2:
        return 'en'
    return 'en' if str(ui_language or '').lower().startswith('en') else 'th'


def message(hit: RedFlagHit, staff_alerted: bool = False, language: str = 'th') -> str:
    """ข้อความแรกต้องบอกให้โทร 1669 เสมอ ตามด้วยโรคที่อาจเกี่ยวข้อง ความเสี่ยง และสิ่งที่ทำระหว่างรอ"""
    rule = hit.rule
    if language == 'en':
        return _message_en(rule, staff_alerted)
    if rule.rule_id == 'self_harm':
        lines = [
            'ถ้าตอนนี้คุณเสี่ยงอันตราย หรือทำร้ายตัวเองไปแล้ว โทร 1669 ทันทีค่ะ',
            'สิ่งที่คุณกำลังเจอฟังดูหนักมาก คุณไม่ต้องผ่านเรื่องนี้คนเดียวนะคะ',
            rule.while_waiting,
        ]
    else:
        lines = [
            'โทร 1669 ทันทีค่ะ',
            f'อาการนี้อาจเกี่ยวข้องกับ{rule.cause} ซึ่ง{rule.risk} ต้องให้แพทย์ตรวจยืนยันโดยเร็ว',
            f'ระหว่างรอ: {rule.while_waiting}',
        ]
    if staff_alerted:
        lines.append('เรื่องนี้เข้าคิวด่วนของทีมแพทย์แล้ว แต่กรุณาอย่ารอการติดต่อกลับ')
    return "\n\n".join(lines)


def title(hit: RedFlagHit, language: str = 'th') -> str:
    return EN_TEXT[hit.rule_id][0] if language == 'en' else hit.rule.title


def _message_en(rule: Rule, staff_alerted: bool) -> str:
    head, cause, risk, while_waiting = EN_TEXT[rule.rule_id]
    if rule.rule_id == 'self_harm':
        lines = [
            'If you are in danger right now, or have already hurt yourself, call 1669 immediately '
            '(Thailand emergency medical service).',
            "What you are going through sounds really hard. You don't have to face it alone.",
            while_waiting[0].upper() + while_waiting[1:] + '.',
        ]
    else:
        lines = [
            'Call 1669 immediately (Thailand emergency medical service).',
            f'This may be related to {cause}, and {risk}. A doctor needs to check you as soon as possible.',
            f'While you wait: {while_waiting}.',
        ]
    if staff_alerted:
        lines.append('Our medical team has been alerted, but please do not wait for us to call you back.')
    return "\n\n".join(lines)
