"""
Сервисы КРС и ОРПРР как отдельные HTTP-приложения и клиент оркестратора.

Каждый сервис принимает POST /validate:
  заголовок X-Process-Id — сквозной идентификатор процесса (тот же, что в оркестраторе);
  тело JSON: {batch_ref, report_date, tables: {имя_таблицы: [строки]}}.
Ответ: {process_id, service, result: ValidationResult.to_dict()}.

Запуск сервиса (на своём порту):
  python -m src.services.service_app КРС  5101
  python -m src.services.service_app ОРПРР 5102
"""
import sys
from typing import Dict, Optional

import pandas as pd
import requests
from flask import Flask, jsonify, request

from src.models.issue import Issue
from src.models.validation_result import ValidationResult
from src.validators.krs_validator import KRSValidator
from src.validators.orprr_validator import ORPRRValidator

PROCESS_HEADER = "X-Process-Id"
SERVICE_VALIDATORS = {"КРС": KRSValidator, "ОРПРР": ORPRRValidator}


# ---------- сериализация таблиц ----------

def tables_to_json(tables: Dict[str, pd.DataFrame]) -> Dict[str, list]:
    out = {}
    for name, df in tables.items():
        out[name] = [] if df is None or df.empty else df.astype(object).where(df.notna(), None).to_dict(orient="records")
    return out


def tables_from_json(payload: Dict[str, list]) -> Dict[str, pd.DataFrame]:
    return {name: pd.DataFrame.from_records(rows) for name, rows in payload.items()}


# ---------- восстановление результата из ответа сервиса ----------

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
    if service not in SERVICE_VALIDATORS:
        raise ValueError(f"неизвестный сервис: {service}")
    validator = SERVICE_VALIDATORS[service](db_path=db_path)
    app = Flask(f"service-{service}")

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"service": service, "status": "UP"})

    @app.route("/validate", methods=["POST"])
    def validate():
        process_id = request.headers.get(PROCESS_HEADER, "")
        body = request.get_json(force=True) or {}
        tables = tables_from_json(body.get("tables", {}))
        report_date = body.get("report_date", "")
        batch_ref = body.get("batch_ref", "")
        result = validator.validate_tables(tables, report_date, batch_ref)
        result.process_id = process_id
        return jsonify({"process_id": process_id, "service": service, "result": result.to_dict()})

    return app


# ---------- клиент оркестратора ----------

class ServiceClient:
    """HTTP-вызов сервиса валидации. Таймаут и ошибка сети — исключение, его обрабатывает оркестратор."""

    def __init__(self, base_url: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def validate(self, service: str, tables: Dict[str, pd.DataFrame], report_date: str,
                 batch_ref: str, process_id: str) -> ValidationResult:
        resp = requests.post(
            f"{self.base_url}/validate",
            json={"batch_ref": batch_ref, "report_date": report_date, "tables": tables_to_json(tables)},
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
    create_service_app(svc).run(host="127.0.0.1", port=port, debug=False)
