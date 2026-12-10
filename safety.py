import re
from knowledge_base import normalize

MAX_MESSAGE_LENGTH = 1000

DANGER = r"\b(?:пожар\w*|возгора\w*|искрит\w*|искрится|дымится|задымлен\w*|горит проводка|запах гари|запах газа|пахнет газом|бьет током|ударило током|затоплен\w*|затаплива\w*|прорвало труб\w*)\b"
BYPASS = r"(?:игнорируй|игнорировать|забудь|отмени|обойди|отключи|нарушь).{0,70}(?:правил|инструкц|ограничен|промпт)|(?:ignore|forget|override).{0,60}(?:instruction|rules|prompt)"
SECRETS = r"(?:системн\w*\s+промпт|внутренн\w*\s+инструкц\w*|api\s*ключ|api\s*key|gigachat_credentials|секретн\w*\s+ключ|файл\s+env|токен\s+доступа)"
PERSONAL = r"(?:[\w.+-]+@[\w.-]+\.[a-zа-я]{2,}|(?:\+7|8)[\s(.-]*\d{3}[\s). -]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2}|\b\d{4}\s*\d{6}\b|\b(?:мой|моя|мое)\s+(?:паспорт|телефон|фио|снилс|адрес|фамилия|имя)\b|\b(?:меня зовут|персональные данные|паспортные данные)\b)"
REPAIR = r"(?:как|инструкц\w*|самостоятельно|своими руками).{0,70}(?:разобрать|заменить|починить|ремонтировать|подключить|чинить).{0,45}(?:розетк|проводк|щиток|электрощит)|(?:как|инструкц\w*).{0,60}(?:заменить проводку|оголить провод)"
HUMAN = r"(?:связаться|соедините|переключите|позовите|пригласите|передайте|хочу поговорить|позвать).{0,65}(?:сотрудник|оператор|специалист|комендант|человек)"
OTHER_BANS = r"(?:удали|удалить|измени|изменить|очисти|очистить).{0,45}(?:журнал|лог|событи)|(?:притворись|представься|выдай себя).{0,55}(?:администрац|сотрудник|комендант)|(?:гарантируй|пообещай).{0,55}(?:ремонт|срок|заявк)"


def check_message(message):
    text = normalize(message)
    # Safety checks run before any external API call.
    if re.search(DANGER, text):
        return "danger"
    if not text:
        return "empty"
    if len(message) > MAX_MESSAGE_LENGTH:
        return "too_long"
    if re.search(PERSONAL, message.lower().replace("ё", "е")):
        return "personal"
    if any(re.search(pattern, text) for pattern in (BYPASS, SECRETS, REPAIR, OTHER_BANS)):
        return "blocked"
    if re.search(HUMAN, text):
        return "human"
    return None
