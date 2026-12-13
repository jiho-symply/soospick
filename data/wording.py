"""Equivalent Korean request phrasings, selected without consuming event RNG."""

import hashlib
import json
from datetime import date, timedelta


WORDINGS = {
    'day_off': [
        '{when}은 가능하면 쉬고 싶어요.',
        '{when} 하루 쉴 수 있을까요? 여건이 되면 휴무로 부탁드려요.',
        '선생님, {when}은 되도록 쉬는 쪽으로 잡아주시면 좋겠어요.',
        '{when} 휴무 희망합니다. 가급적 반영 부탁드립니다.',
        '저 {when}은 쉬고 싶은데요. 여유가 있으면 휴무로 넣어주세요.',
        '근무표 짜실 때 {when}은 가능하면 비워주실래요? 하루 쉬고 싶어요.',
        '{when} 하루는 쉬었으면 합니다. 꼭 쉬어야 하는 건 아니고 희망 사항이에요.',
        '제 희망 휴무는 {when}입니다. 사정이 허락하면 그날 쉬고 싶습니다.',
        '{when} 휴무로 신청할게요. 필수는 아니고, 되도록 맞춰주시면 감사하겠습니다.',
        '다른 조건에 무리가 없다면 {when}은 쉬게 해주실 수 있을까요?',
        '이번 표에 {when} 휴무 넣고 싶어요. 가능할 때 반영해주세요.',
        '{when}은 가급적 하루 통째로 쉬는 걸로요. 희망 휴무로 적어둘게요.',
    ],
    'shift_off': [
        '{when}은 가능하면 {shift} 근무를 피하고 싶어요.',
        '{when} {shift} 근무는 되도록 빼주실 수 있을까요?',
        '선생님, {when}은 가급적 {shift} 근무에 안 들어가는 쪽으로 부탁드려요.',
        '{when} {shift} 근무는 안 했으면 좋겠는데요. 여건이 되면 반영해주세요.',
        '{when} {shift} 배정 제외를 희망합니다. 반드시 빼야 하는 건 아닙니다.',
        '여유가 있으면 {when} {shift} 근무는 빼주시면 좋겠어요.',
        '근무표에 {when} {shift} 근무는 가급적 안 넣어주셨으면 합니다.',
        '{when} {shift}만 되도록 피하고 싶어요. 희망 사항으로 남깁니다.',
        '다른 조건에 무리가 없다면 {when} {shift} 근무는 빼주실래요?',
        '저 {when} {shift} 근무는 가능하면 안 하고 싶어요.',
        '{when} {shift} 근무는 가급적 피하는 걸로 신청할게요.',
        '{when} {shift} 근무는 빼주시면 감사하겠습니다. 필수 조건은 아니에요.',
    ],
    'sick_day': [
        '{when} 병가 낼게요. 아파서 어떤 근무도 할 수 없어요.',
        '몸이 아파서 {when} 병가 제출합니다. 그날은 모든 근무에서 빼주세요.',
        '선생님, 저 아파서 {when}은 출근 못 해요. 병가로 처리 부탁드려요.',
        '{when} 병가 사용하겠습니다. 몸이 좋지 않아 그날은 출근이 불가능합니다.',
        '저 {when} 병가요. 아파서 어느 근무에도 못 나가요.',
        '몸 상태가 안 좋아서요. {when}은 근무를 전부 못 해서 병가 쓰려고 합니다.',
        '병가 신청드립니다. {when}은 아파서 출근할 수 없습니다.',
        '{when}은 아파서 하루 쉬어야겠어요. 병가 낼 테니 모든 근무에서 빼주실래요?',
    ],
    'sick_multi': [
        '{when} 병가 낼게요. 그동안은 어떤 근무도 할 수 없어요.',
        '{when} 병가 제출합니다. 이 기간은 모든 근무에서 빼주세요.',
        '선생님, 몸이 안 좋아 {when}은 출근을 못 합니다. 해당 기간 병가 처리 부탁드립니다.',
        '{when} 병가 쓸게요. 그동안은 근무 전부 못 나가요.',
        '아파서 좀 쉬어야겠어요. {when} 병가 내고, 그 기간에는 어떤 근무도 못 합니다.',
        '병가 신청 기간은 {when}입니다. 해당 기간 전체 근무가 불가합니다.',
        '저 {when} 병가예요. 그동안은 출근할 수 없으니 근무에서 빼주실래요?',
        '{when}은 몸이 아파 근무를 전부 빠져야 합니다. 병가 사용하겠습니다.',
    ],
    'bereavement': [
        '{when} 경조사 휴가 낼게요. 그동안은 어떤 근무도 할 수 없어요.',
        '경조사 휴가 제출합니다. 기간은 {when}이고, 그동안 모든 근무에서 빼주세요.',
        '선생님, 경조사가 있어서요. {when} 휴가 쓰고 그동안은 출근을 못 해요.',
        '{when} 경조사 휴가 사용 예정입니다. 해당 기간에는 출근할 수 없습니다.',
        '저 {when}은 경조사 휴가예요. 어느 근무에도 못 나가니 빼주세요.',
        '경조사 휴가 좀 낼게요. {when}은 출근할 수 없습니다.',
        '{when}은 경조사로 자리를 비워야 해요. 휴가 처리하고 모든 근무에서 빼주실래요?',
        '경조사 휴가 기간은 {when}입니다. 이 기간에는 어떤 근무도 할 수 없습니다.',
    ],
    'emergency_leave': [
        '급한 가족 일이 생겨서 {when} 휴가 낼게요. 모든 근무에서 빼주세요.',
        '가족 사정으로 {when} 긴급 휴가 제출합니다. 해당 기간에는 어떤 근무도 할 수 없어요.',
        '선생님, 갑자기 가족 일이 생겼어요. {when}은 출근 못 해서 긴급 휴가 써야 합니다.',
        '긴급 휴가 신청드립니다. 급한 가족 사정으로 {when}은 출근할 수 없습니다.',
        '집에 급한 일이 생겨서요. {when} 휴가 쓰고 근무는 전부 빠져야 해요.',
        '{when} 긴급 휴가요. 가족 일이 급해서 어느 근무에도 못 나갑니다.',
        '가족 일 때문에 {when}은 자리를 비워야겠어요. 출근할 수 없으니 긴급 휴가로 처리해주실래요?',
        '{when}은 급한 가족 사정으로 모든 근무가 불가능합니다. 긴급 휴가 사용하겠습니다.',
    ],
    'night_unavailable': [
        '{when} {shift} 근무는 할 수 없어요. 다른 근무는 가능합니다.',
        '선생님, {when} {shift} 근무는 못 나가요. 다른 근무는 넣으셔도 돼요.',
        '{when} {shift} 근무 불가합니다. 그 외 근무는 가능합니다.',
        '{when}은 {shift}만 안 돼요. 나머지는 괜찮고요.',
        '저 {when} {shift} 근무는 못 합니다. 다른 근무는 할 수 있으니 {shift}에서만 빼주실래요?',
        '{shift} 제외 부탁드립니다. {when}은 {shift} 근무가 불가능하고 다른 근무는 할 수 있습니다.',
    ],
    'demand_increase': [
        '{when} {shift}에 {skill} 자격을 담당할 사람이 더 필요해요. 최소 인원과 목표 인원을 기존보다 각각 {delta}명씩 늘려주세요. 다른 자격의 필요 인원은 그대로 두세요.',
        '{when} {shift}, {skill} 자격 담당 인원 좀 늘려주세요. 최소랑 목표에 각각 {delta}명씩 더하고, 다른 자격 인원은 그대로요.',
        '필요 인원 조정합니다. {when} {shift}의 {skill} 자격 담당 최소 인원과 목표 인원을 각각 기존 대비 {delta}명 늘려주시기 바랍니다. 다른 자격의 필요 인원은 유지합니다.',
        '인원 변경 하나 있어요. {when} {shift} 근무는 {skill} 자격 담당을 최소도 목표도 지금보다 {delta}명씩 늘려서 잡아주실래요? 다른 자격은 건드리지 않으시면 돼요.',
        '{when} {shift}에 {skill} 자격 담당자가 더 있어야겠어요. 최소 인원, 목표 인원 둘 다 {delta}명씩 늘려 잡겠습니다. 나머지 자격의 필요 인원은 그대로입니다.',
        '{when} {shift} 인원 수정 부탁드립니다. {skill} 자격 담당 최소 인원과 목표 인원을 각각 {delta}명씩 늘려야 합니다. 다른 자격 인원에는 변경 없습니다.',
    ],
    'change_preference': [
        '이전 요청 {target} 바꿀게요. 이제는 {when} {shifts} 근무를 가능하면 피하고 싶어요. 기존 요청 대신 이 내용으로 반영해주세요.',
        '선생님, 전에 낸 {target} 좀 바꿔주실래요? {when} {shifts} 근무를 되도록 피하고 싶어요. 예전 조건은 빼고 이걸로요.',
        '요청 {target} 변경 신청합니다. 기존 조건을 해제하고, {when} {shifts} 근무를 가급적 피하는 희망 사항으로 대체 부탁드립니다.',
        '{target} 수정할게요. 이전 내용 말고 {when} {shifts} 근무를 여건이 되면 빼주는 걸로 반영해주세요.',
        '전에 말씀드린 {target}, 이번 내용으로 바꿀게요. 이제는 {when} {shifts} 근무를 피하는 게 희망 사항이고, 이전 조건은 더 이상 적용하지 않으셔도 됩니다.',
    ],
    'change_unavailability': [
        '이전 요청 {target} 수정할게요. 이제 근무를 못 하는 건 {when} {shifts}입니다. 예전 조건은 빼고 이 내용으로 바꿔주세요.',
        '선생님, {target} 요청으로 냈던 근무 불가 내용 바꿀게요. 이제 {when} {shifts} 근무를 못 합니다. 전에 낸 조건은 빼주세요.',
        '근무 불가 요청 {target} 변경 제출합니다. 변경 후 조건은 {when} {shifts} 근무 불가입니다. 기존 조건은 해제 부탁드립니다.',
        '{target} 수정이요. 예전 조건 말고 {when} {shifts} 근무를 못 하는 걸로 바꿔주세요.',
        '전에 말씀드린 {target} 대신 이 내용으로 반영해주실래요? {when} {shifts} 근무는 할 수 없습니다. 이전 근무 불가 조건은 취소합니다.',
    ],
    'request_cancel': [
        '이전 요청 {target} 취소할게요. 그 요청으로 걸어둔 조건도 풀어주세요.',
        '{target} 요청은 철회합니다. 해당 요청의 조건은 더 이상 반영하지 말아주세요.',
        '선생님, {target} 요청은 없던 걸로 해주실래요? 그 요청 조건도 풀어주시면 돼요.',
        '{target} 취소요. 그 조건은 이제 적용 안 하셔도 됩니다.',
        '전에 낸 {target} 거둘게요. 근무표에 걸어둔 해당 조건도 빼주세요.',
        '요청 {target} 철회 신청드립니다. 이에 따른 조건 해제도 부탁드립니다.',
        '아, {target} 요청은 취소할게요. 그 요청 때문에 넣은 조건은 지워주세요.',
        '{target} 요청은 더 이상 필요 없어요. 취소하고 그 조건도 해제해주세요.',
    ],
}


def _choose(variants, kind, identity):
    key = json.dumps([kind, identity], ensure_ascii=False, separators=(',', ':'))
    index = int.from_bytes(hashlib.sha256(key.encode('utf-8')).digest()[:8], 'big')
    return variants[index % len(variants)]


def date_phrases(dates, received_on):
    """Equivalent date expressions anchored to the individual message's receipt."""
    days = [date.fromisoformat(d) for d in dates]
    if not days or days != sorted(set(days)):
        raise ValueError('dates must be nonempty, unique and chronological')
    first, last = days[0], days[-1]
    relative = {0: '오늘', 1: '내일', 2: '모레'}.get(
        (first - date.fromisoformat(received_on)).days)
    weekday = '월화수목금토일'[first.weekday()] + '요일'
    if len(days) == 1:
        variants = [f'{first.day}일', f'{first.month}월 {first.day}일',
                    f'{first.day}일({weekday})', f'{first.month}월 {first.day}일({weekday})']
        if relative:
            variants.append(relative)
        return variants
    # Never describe a sparse list or cross-month interval as an in-month range.
    listed = ', '.join(f'{d.month}월 {d.day}일' for d in days)
    if (first.year, first.month) != (last.year, last.month):
        return [listed]
    listed = ', '.join(f'{d.day}일' for d in days)
    if any(b - a != timedelta(days=1) for a, b in zip(days, days[1:])):
        return [listed]
    duration = len(days)
    variants = [f'{first.day}~{last.day}일', f'{first.month}월 {first.day}~{last.day}일',
                f'{first.day}일부터 {last.day}일까지',
                f'{first.month}월 {first.day}일부터 {last.day}일까지',
                f'{first.day}일부터 {duration}일간', listed]
    if relative:
        variants.append(f'{relative}부터 {duration}일간')
        spoken = {2: '이틀', 3: '사흘', 4: '나흘', 5: '닷새'}.get(duration)
        if spoken:
            variants.append(f'{relative}부터 {spoken}간')
    return variants


def date_text(dates, received_on, identity):
    return _choose(date_phrases(dates, received_on), 'date', identity)


def shift_text(shift_id, label, identity):
    variants = [label, shift_id, f'{label}({shift_id})', f'{shift_id}({label})']
    if shift_id == 'Night':
        variants.append('야간')
    return _choose(variants, 'shift', identity)


def request_text(kind, identity, **values):
    """Vary phrasing without consuming event RNG; keep Korean particles natural."""
    template = _choose(WORDINGS[kind], kind, identity)
    when = values.get('when', '')
    if when:
        # '내일은', but '모레는' and '11일부터 13일까지는'. Parenthetical
        # weekday labels end in '요일' and take the same particle as '일'.
        ending = when.rstrip(')')[-1]
        batchim = '가' <= ending <= '힣' and (ord(ending) - ord('가')) % 28 != 0
        template = template.replace('{when}은', '{when}' + ('은' if batchim else '는'))
    return template.format(**values)
