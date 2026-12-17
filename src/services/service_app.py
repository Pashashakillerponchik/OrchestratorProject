"""
Сервисы КРС и ОРПРР как отдельные HTTP-приложения со своими БД.

Каждый сервис владеет своей базой (КРС — KRS_DB_PATH, ОРПРР — ORPRR_DB_PATH) и сам
загружает свои таблицы на дату отчёта. Оркестратор таблицы в запросе не передаёт.

Эндпоинты:
  GET  /health                 — состояние сервиса
  GET  /tables?report_date=... — колонки профиля (column_profile) по таблицам сервиса, полные имена
  POST /validate               — валидация своих таблиц; заголовок X-Process-Id
                                 тело {batch_ref, report_date}; ответ {process_id, service, result}
  POST /reload                 — восстановить БД сервиса из его Excel
  POST /generate               — генерация тестовых данных в своей БД (тело: tables, all_errors, auto_errors)
  POST /calc                   — расчёт сервиса по своим данным (КРС: экспозиция контрагента;
                                 ОРПРР: рыночный риск по позициям и ОВП); заголовок X-Process-Id
  GET  /data/tables            — список таблиц своей БД
  GET  /data/table-data        — данные таблицы (table_name, limit)

Запуск:
  python -m src.services.service_app КРС  5101
  python -m src.services.service_app ОРПРР 5102
"""
import sys
from typing import Dict, List, Optional

import pandas as pd
import requests
from flask import Flask, jsonify, request

from config import KRS_DB, ORPRR_DB
from src.db.db_loader import KRSDataLoader, ORPRRDataLoader
from src.models.issue import Issue
from src.models.validation_result import ValidationResult
from src.services.column_profile import service_profile, SHORT_TO_FULL
from src.services.data_ops import generate_into_db, list_tables, read_table_data
from src.ui.smart_data_generator import today_str
from src.services.calc import counterparty_exposure, position_market_risk
from src.services.excel_loader import load_service_excel
from src.ui.smart_data_generator import SmartDataGenerator
from src.validators.krs_validator import KRSValidator
from src.validators.orprr_validator import ORPRRValidator

PROCESS_HEADER = "X-Process-Id"

SERVICE_CONFIG = {
    "КРС": {"db": KRS_DB, "loader": KRSDataLoader, "validator": KRSValidator},
    "ОРПРР": {"db": ORPRR_DB, "loader": ORPRRDataLoader, "validator": ORPRRValidator},
}


# ---------- сериализация ----------

def _rows(df: Optional[pd.DataFrame], columns: Optional[List[str]] = None) -> list:
    if df is None or df.empty:
        return []
    if columns:
        df = df[[c for c in columns if c in df.columns]]
    return df.astype(object).where(df.notna(), None).to_dict(orient="records")


def result_from_dict(d: Dict) -> ValidationResult:
    r = ValidationResult(batch_ref=d.get("batch_ref", ""), report_date=d.get("report_date", ""))
    for it in d.get("issues", []):
        r.add_issue(Issue(severity=it["severity"], check=it["check"], message=it["message"],
                          row=it.get("row"), column=it.get("column"), value=it.get("value"),
                          table=it.get("table")))
    r.tables_validated = d.get("tables_validated", {})
    r.process_id = d.get("process_id", "")
    r.consistency_stats = d.get("consistency_stats", [])
    r.finish()
    return r


# ---------- сервис ----------

def create_service_app(service: str, db_path: Optional[str] = None) -> Flask:
    if service not in SERVICE_CONFIG:
        raise ValueError(f"неизвестный сервис: {service}")
    cfg = SERVICE_CONFIG[service]
    db = str(db_path or cfg["db"])
    loader = cfg["loader"](db)
    validator = cfg["validator"](db_path=db)
    generator = SmartDataGenerator()
    key_map = SHORT_TO_FULL[service]  # короткий ключ загрузчика -> полное имя таблицы
    app = Flask(f"service-{service}")

    # БД сервиса наполняет сам сервис из своего Excel при старте
    load_service_excel(service, db_file=db)

    def load_own(report_date: str) -> Dict[str, pd.DataFrame]:
        """Таблицы сервиса по коротким ключам загрузчика (как ждёт валидатор)."""
        return loader.load_all_tables(report_date)

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"service": service, "status": "UP", "db": db})

    @app.route("/tables", methods=["GET"])
    def tables():
        """Колонки профиля по полным именам таблиц — для сверки и сквозных проверок оркестратора."""
        report_date = request.args.get("report_date", "")
        loaded = load_own(report_date)
        profile = service_profile(service)
        out = {}
        for key, df in loaded.items():
            full = SHORT_TO_FULL[service].get(key, key)
            cols = profile.get(full)
            if cols:
                out[full] = _rows(df, cols)
        return jsonify({"service": service, "report_date": report_date, "tables": out})

    @app.route("/validate", methods=["POST"])
    def validate():
        process_id = request.headers.get(PROCESS_HEADER, "")
        body = request.get_json(force=True) or {}
        report_date = body.get("report_date", "")
        batch_ref = body.get("batch_ref", "")
        tables_own = load_own(report_date)
        result = validator.validate_tables(tables_own, report_date, batch_ref)
        result.process_id = process_id
        return jsonify({"process_id": process_id, "service": service, "result": result.to_dict()})

    @app.route("/reload", methods=["POST"])
    def reload_data():
        ok = load_service_excel(service, db_file=db)
        return jsonify({"service": service, "success": bool(ok)}), (200 if ok else 500)

    @app.route("/generate", methods=["POST"])
    def generate():
        body = request.get_json(force=True) or {}
        tables_config = body.get("tables", [])
        if not tables_config:
            return jsonify({"error": "tables configuration required"}), 400
        auto_errors = bool(body.get("auto_errors", False))
        all_errors = bool(body.get("all_errors", False))
        default_error_rate = (80 if service == "КРС" else 70) if auto_errors else 0
        mapping = key_map if service == "ОРПРР" else {}
        report_date = body.get("report_date") or None  # дата отчёта из интерфейса; None -> сегодня
        try:
            result = generate_into_db(db, tables_config, default_error_rate=default_error_rate,
                                      all_errors=all_errors, key_mapping=mapping, generator=generator,
                                      report_date=report_date)
        except Exception as e:
            return jsonify({"error": f"Database error: {e}"}), 500
        result["service"] = service
        result["report_date"] = report_date or today_str()
        return jsonify(result)

    @app.route("/calc", methods=["POST"])
    def calc():
        process_id = request.headers.get(PROCESS_HEADER, "")
        report_date = (request.get_json(silent=True) or {}).get("report_date", "")
        own = load_own(report_date)
        if service == "КРС":
            ce = counterparty_exposure(own.get("trades"))
            result = {"counterparty_exposure": ce.to_dict(orient="records"),
                      "total_exposure": round(float(ce["exposure"].sum()), 2) if not ce.empty else 0.0}
        else:
            emissions = own.get("emissions")
            result = position_market_risk(own.get("positions"), own.get("limits"), emissions)
        return jsonify({"process_id": process_id, "service": service, "report_date": report_date, "result": result})

    @app.route("/data/tables", methods=["GET"])
    def data_tables():
        tables = list_tables(db)
        return jsonify({"service": service, "tables": tables, "count": len(tables)})

    @app.route("/data/table-data", methods=["GET"])
    def data_table():
        table_name = request.args.get("table_name")
        if not table_name:
            return jsonify({"error": "table_name required"}), 400
        limit = request.args.get("limit", 1000, type=int)
        try:
            out = read_table_data(db, table_name, limit)
        except Exception as e:
            return jsonify({"error": f"Database error: {e}"}), 500
        return jsonify({"success": True, "service": service, "table_name": table_name, **out})

    return app


# ---------- клиент оркестратора ----------

class ServiceClient:
    """HTTP-клиент сервиса. Ошибки сети и HTTP — исключения, их обрабатывает оркестратор."""

    def __init__(self, base_url: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def calc(self, report_date: str, process_id: str) -> Dict:
        resp = requests.post(f"{self.base_url}/calc", json={"report_date": report_date},
                             headers={PROCESS_HEADER: process_id}, timeout=self.timeout)
        resp.raise_for_status()
        body = resp.json()
        if body.get("process_id") != process_id:
            raise RuntimeError(f"чужой process_id в расчёте: {body.get('process_id')}")
        return body["result"]

    def reload(self) -> bool:
        resp = requests.post(f"{self.base_url}/reload", timeout=self.timeout)
        return resp.ok and resp.json().get("success", False)

    def generate(self, payload: Dict) -> Dict:
        resp = requests.post(f"{self.base_url}/generate", json=payload, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def list_tables(self) -> Dict:
        resp = requests.get(f"{self.base_url}/data/tables", timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def table_data(self, table_name: str, limit: int = 1000) -> Dict:
        resp = requests.get(f"{self.base_url}/data/table-data",
                            params={"table_name": table_name, "limit": limit}, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def tables(self, report_date: str) -> Dict[str, list]:
        resp = requests.get(f"{self.base_url}/tables", params={"report_date": report_date},
                            timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()["tables"]

    def validate(self, service: str, report_date: str, batch_ref: str, process_id: str) -> ValidationResult:
        resp = requests.post(
            f"{self.base_url}/validate",
            json={"batch_ref": batch_ref, "report_date": report_date},
            headers={PROCESS_HEADER: process_id},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        body = resp.json()
        if body.get("process_id") != process_id:
            raise RuntimeError(f"сервис {service} вернул чужой process_id: {body.get('process_id')}")
        return result_from_dict(body["result"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python -m src.services.service_app <КРС|ОРПРР> <порт>")
        sys.exit(2)
    svc, port = sys.argv[1], int(sys.argv[2])
    import flask.cli
    flask.cli.show_server_banner = lambda *args, **kwargs: None  # без предупреждения dev-сервера
    import logging as _logging
    _logging.getLogger("werkzeug").setLevel(_logging.ERROR)
    create_service_app(svc).run(host="127.0.0.1", port=port, debug=False, threaded=True)
