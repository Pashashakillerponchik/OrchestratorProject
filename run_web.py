#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Точка входа оркестратора: поднимает сервисы КРС и ОРПРР и веб-интерфейс одной командой.

  python run_web.py                  — сервисы КРС/ОРПРР запускаются автоматически, затем веб на :5000
  python run_web.py --no-services    — сервисы уже запущены вручную; только веб
  python run_web.py --port 8080      — другой порт веб-интерфейса

Порты сервисов: KRS_SERVICE_PORT (по умолчанию 5101), ORPRR_SERVICE_PORT (5102).
Базы сервисов: KRS_DB_PATH / ORPRR_DB_PATH (по умолчанию BD/krs.db, BD/orprr.db).
"""
import argparse
import atexit
import logging
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import requests

PROJECT = Path(__file__).parent.absolute()
sys.path.insert(0, str(PROJECT))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('run_web')

SERVICES = [
    # имя, порт-переменная, порт по умолчанию, переменная адреса для оркестратора
    ('КРС', 'KRS_SERVICE_PORT', 5101, 'KRS_SERVICE_URL'),
    ('ОРПРР', 'ORPRR_SERVICE_PORT', 5102, 'ORPRR_SERVICE_URL'),
]

_children = []


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(('127.0.0.1', port)) != 0


def _stop_children():
    for name, proc in _children:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            logger.info(f"⏹  сервис {name} остановлен")
    _children.clear()


def start_services() -> None:
    """Поднять сервисы КРС и ОРПРР, дождаться ответа /health, прописать адреса в окружение."""
    from config import KRS_DB, ORPRR_DB  # пути к БД с учётом KRS_DB_PATH / ORPRR_DB_PATH

    db_for = {'КРС': str(KRS_DB), 'ОРПРР': str(ORPRR_DB)}
    atexit.register(_stop_children)

    for name, port_var, default_port, url_var in SERVICES:
        port = int(os.environ.get(port_var, default_port))
        if not _port_free(port):
            logger.error(f"❌ порт {port} занят (сервис {name}). Освободите порт или задайте {port_var}")
            _stop_children()
            sys.exit(1)

        env = dict(os.environ)
        env['KRS_DB_PATH' if name == 'КРС' else 'ORPRR_DB_PATH'] = db_for[name]
        proc = subprocess.Popen(
            [sys.executable, '-m', 'src.services.service_app', name, str(port)],
            cwd=str(PROJECT), env=env,
        )
        _children.append((name, proc))
        logger.info(f"▶  сервис {name} запускается на порту {port} (БД: {db_for[name]})")

    # ждём готовности каждого сервиса
    for name, port_var, default_port, url_var in SERVICES:
        port = int(os.environ.get(port_var, default_port))
        url = f"http://127.0.0.1:{port}"
        ready = False
        for _ in range(120):  # до ~30 с
            proc = dict(_children)[name]
            if proc.poll() is not None:
                logger.error(f"❌ сервис {name} завершился с кодом {proc.returncode} — см. вывод выше")
                _stop_children()
                sys.exit(1)
            try:
                if requests.get(f"{url}/health", timeout=1).ok:
                    ready = True
                    break
            except requests.RequestException:
                pass
            time.sleep(0.25)
        if not ready:
            logger.error(f"❌ сервис {name} не ответил на {url}/health за 30 с")
            _stop_children()
            sys.exit(1)
        os.environ[url_var] = url
        logger.info(f"✅ сервис {name} готов: {url}")


def main():
    parser = argparse.ArgumentParser(description='Оркестратор бизнес-процессов')
    parser.add_argument('--no-services', action='store_true',
                        help='не запускать сервисы КРС/ОРПРР (они уже запущены вручную)')
    parser.add_argument('--port', type=int, default=int(os.environ.get('API_PORT', 5000)),
                        help='порт веб-интерфейса (по умолчанию 5000)')
    args = parser.parse_args()

    if not args.no_services:
        start_services()
    else:
        logger.info("сервисы не запускаются (--no-services): адреса берутся из KRS_SERVICE_URL / ORPRR_SERVICE_URL")
        if not os.environ.get('KRS_SERVICE_URL') or not os.environ.get('ORPRR_SERVICE_URL'):
            logger.warning("⚠️  KRS_SERVICE_URL / ORPRR_SERVICE_URL не заданы — процесс не получит данные сервисов")

    # импорт после выставления адресов: config читает их из окружения
    from src.orchestrator.orchestrator import Orchestrator
    from src.ui.api import OrchestratorAPI

    api = OrchestratorAPI(Orchestrator())
    logger.info(f"🌐 веб-интерфейс: http://localhost:{args.port}/dashboard")
    try:
        api.run(host='0.0.0.0', port=args.port, debug=False)
    except KeyboardInterrupt:
        logger.info("⏹  остановка")
    finally:
        _stop_children()


if __name__ == '__main__':
    main()
