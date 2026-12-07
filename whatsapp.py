import re
from urllib.parse import quote


def find_phones(text):
    pattern = r'(?<!\d)(?:\+?\d[\d\s()\-]{8,}\d)(?!\d)'
    matches = re.findall(pattern, text)

    phones = []

    for match in matches:
        digits = re.sub(r'\D', '', match)

        if len(digits) == 11 and digits.startswith('8'):
            digits = '7' + digits[1:]

        if len(digits) == 11 and digits.startswith('7'):
            if digits not in phones:
                phones.append(digits)

    return phones


def make_message(post_text):
    text = post_text.lower()

    if 'таргет' in text or 'target' in text:
        direction = 'настройку и ведение таргетированной рекламы'
    elif 'дизайн' in text or 'дизайнер' in text:
        direction = 'создание дизайна и рекламных материалов'
    elif 'контент' in text or 'видеограф' in text or 'видео' in text:
        direction = 'создание контента и видеоматериалов'
    else:
        direction = 'комплексное ведение социальных сетей и SMM-продвижение'

    return (
        'Здравствуйте! Увидел ваше объявление о поиске специалиста. '
        'Изучил требования и хотел бы предложить рассмотреть сотрудничество '
        'с нашей командой из 4 специалистов. Мы занимаемся SMM и интернет-маркетингом '
        f'и можем помочь вам с {direction}. '
        'Буду рад обсудить ваши задачи и возможный формат сотрудничества. '
        'Хорошего дня!'
    )


def make_whatsapp_link(phone, message):
    return f"https://wa.me/{phone}?text={quote(message)}"
