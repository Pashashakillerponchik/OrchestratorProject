"""
Swagger UI конфигурация для API
"""

SWAGGER_SPEC = {
    "openapi": "3.0.0",
    "info": {
        "title": " Orchestrator API",
        "description": "REST API для оркестрации микросервисов КРС и ОРПРР. Валидация данных, отслеживание, дашборд.",
        "version": "1.0.0",
        "contact": {
            "name": "Support",
            "url": "https://github.com/orchestrator"
        },
        "license": {
            "name": "MIT"
        }
    },
    "servers": [
        {
            "url": "http://localhost:5000",
            "description": "Development server"
        }
    ],
    "tags": [
        {
            "name": "Health",
            "description": "Проверка статуса сервера"
        },
        {
            "name": "Process",
            "description": "Управление процессами оркестрации"
        },
        {
            "name": "Validation",
            "description": "Валидация и запуск оркестрации"
        },
        {
            "name": "Dashboard",
            "description": "Статистика и метрики"
        },
        {
            "name": "Schemas",
            "description": "Структуры данных микросервисов"
        }
    ],
    "paths": {
        "/api/health": {
            "get": {
                "summary": "Проверка здоровья системы",
                "description": "Возвращает статус сервера и информацию о версии",
                "tags": ["Health"],
                "operationId": "getHealth",
                "responses": {
                    "200": {
                        "description": "Сервер работает",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "status": {"type": "string", "example": "OK"},
                                        "timestamp": {"type": "string", "format": "date-time"},
                                        "version": {"type": "string", "example": "1.0.0"},
                                        "service": {"type": "string", "example": "Orchestrator API"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/process/start": {
            "post": {
                "summary": "Начать новый процесс оркестрации",
                "description": "Создаёт новый процесс с уникальным ID для отслеживания",
                "tags": ["Process"],
                "operationId": "startProcess",
                "requestBody": {
                    "description": "Параметры процесса",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "batch_ref": {
                                        "type": "string",
                                        "description": "Идентификатор партии данных",
                                        "example": "BATCH_2024_01_30_001"
                                    },
                                    "report_date": {
                                        "type": "string",
                                        "format": "date",
                                        "description": "Дата отчёта",
                                        "example": "2024-01-30"
                                    }
                                },
                                "required": ["report_date"]
                            }
                        }
                    },
                    "required": True
                },
                "responses": {
                    "201": {
                        "description": "Процесс создан",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "process_id": {"type": "string", "format": "uuid"},
                                        "batch_ref": {"type": "string"},
                                        "report_date": {"type": "string", "format": "date"},
                                        "status": {"type": "string", "example": "STARTED"},
                                        "timestamp": {"type": "string", "format": "date-time"}
                                    }
                                }
                            }
                        }
                    },
                    "400": {"description": "Неверные параметры"}
                }
            }
        },
        "/api/process/{process_id}/status": {
            "get": {
                "summary": "Получить статус процесса",
                "description": "Возвращает текущий статус и информацию о процессе",
                "tags": ["Process"],
                "operationId": "getProcessStatus",
                "parameters": [
                    {
                        "name": "process_id",
                        "in": "path",
                        "required": True,
                        "description": "ID процесса (UUID)",
                        "schema": {"type": "string", "format": "uuid"}
                    }
                ],
                "responses": {
                    "200": {
                        "description": "Информация о процессе",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "process_id": {"type": "string"},
                                        "batch_ref": {"type": "string"},
                                        "report_date": {"type": "string"},
                                        "status": {"type": "string", "enum": ["STARTED", "RUNNING", "COMPLETED", "FAILED"]},
                                        "steps": {"type": "array"}
                                    }
                                }
                            }
                        }
                    },
                    "404": {"description": "Процесс не найден"}
                }
            }
        },
        "/api/process/{process_id}/lineage": {
            "get": {
                "summary": "Получить Data Lineage процесса",
                "description": "Отслеживание жизненного цикла данных (ISINs, сделки, позиции)",
                "tags": ["Process"],
                "operationId": "getLineage",
                "parameters": [
                    {
                        "name": "process_id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string", "format": "uuid"}
                    }
                ],
                "responses": {
                    "200": {
                        "description": "Информация об отслеживании данных",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "process_id": {"type": "string"},
                                        "summary": {"type": "object"},
                                        "lineage_records": {"type": "array"},
                                        "data_gaps": {"type": "object"},
                                        "report": {"type": "string"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/processes": {
            "get": {
                "summary": "Список всех процессов",
                "description": "Возвращает список последних процессов с фильтрацией",
                "tags": ["Process"],
                "operationId": "listProcesses",
                "parameters": [
                    {
                        "name": "limit",
                        "in": "query",
                        "schema": {"type": "integer", "default": 50, "maximum": 1000},
                        "description": "Максимальное количество процессов"
                    }
                ],
                "responses": {
                    "200": {
                        "description": "Список процессов",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "total": {"type": "integer"},
                                        "limit": {"type": "integer"},
                                        "count": {"type": "integer"},
                                        "processes": {"type": "array"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/validate/sample": {
            "get": {
                "summary": "Получить примеры данных",
                "description": "Возвращает примеры данных КРС и ОРПРР для тестирования",
                "tags": ["Validation"],
                "operationId": "getSampleData",
                "responses": {
                    "200": {
                        "description": "Примеры данных",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "batch_ref": {"type": "string"},
                                        "report_date": {"type": "string"},
                                        "krs_tables": {"type": "object", "additionalProperties": {"type": "array"}},
                                        "orprr_tables": {"type": "object", "additionalProperties": {"type": "array"}}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/validate/orchestrate": {
            "post": {
                "summary": "Запустить оркестрацию",
                "description": "Выполняет полную валидацию КРС и ОРПРР с анализом данных",
                "tags": ["Validation"],
                "operationId": "orchestrate",
                "requestBody": {
                    "description": "Данные для валидации",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "batch_ref": {
                                        "type": "string",
                                        "description": "Идентификатор партии",
                                        "example": "BATCH_2024_01_30_001"
                                    },
                                    "report_date": {
                                        "type": "string",
                                        "format": "date",
                                        "description": "Дата отчёта",
                                        "example": "2024-01-30"
                                    },
                                    "krs_tables": {
                                        "type": "object",
                                        "description": "Таблицы КРС в формате {название: [записи]}",
                                        "additionalProperties": {"type": "array"}
                                    },
                                    "orprr_tables": {
                                        "type": "object",
                                        "description": "Таблицы ОРПРР в формате {название: [записи]}",
                                        "additionalProperties": {"type": "array"}
                                    }
                                },
                                "required": ["batch_ref", "report_date", "krs_tables", "orprr_tables"]
                            }
                        }
                    },
                    "required": True
                },
                "responses": {
                    "200": {
                        "description": "Результаты оркестрации",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "process_id": {"type": "string"},
                                        "status": {"type": "string", "enum": ["SUCCESS", "FAILED"]},
                                        "krs_validation": {"type": "object"},
                                        "orprr_validation": {"type": "object"},
                                        "cross_service_issues": {"type": "array"},
                                        "summary": {"type": "object"}
                                    }
                                }
                            }
                        }
                    },
                    "400": {"description": "Неверные данные"},
                    "500": {"description": "Ошибка сервера"}
                }
            }
        },
        "/api/dashboard/summary": {
            "get": {
                "summary": "Сводка дашборда",
                "description": "Статистика по всем процессам",
                "tags": ["Dashboard"],
                "operationId": "getDashboardSummary",
                "responses": {
                    "200": {
                        "description": "Сводка дашборда",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "total_processes": {"type": "integer"},
                                        "successful": {"type": "integer"},
                                        "failed": {"type": "integer"},
                                        "success_rate": {"type": "number"},
                                        "recent_processes": {"type": "array"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/dashboard/stats": {
            "get": {
                "summary": "Статистика",
                "description": "Расширенная статистика по процессам и сервисам",
                "tags": ["Dashboard"],
                "operationId": "getDashboardStats",
                "responses": {
                    "200": {
                        "description": "Статистика",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "total_processes": {"type": "integer"},
                                        "total_issues": {"type": "integer"},
                                        "total_tables_validated": {"type": "integer"},
                                        "avg_issues_per_process": {"type": "number"},
                                        "services_with_issues": {"type": "object"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/validators/krs/schema": {
            "get": {
                "summary": "Схема КРС",
                "description": "Структура таблиц и колонок микросервиса КРС",
                "tags": ["Schemas"],
                "operationId": "getKRSSchema",
                "responses": {
                    "200": {
                        "description": "Схема КРС",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "additionalProperties": {"type": "array", "items": {"type": "string"}}
                                }
                            }
                        }
                    }
                }
            }
        },
        "/api/validators/orprr/schema": {
            "get": {
                "summary": "Схема ОРПРР",
                "description": "Структура таблиц и колонок микросервиса ОРПРР",
                "tags": ["Schemas"],
                "operationId": "getORPRRSchema",
                "responses": {
                    "200": {
                        "description": "Схема ОРПРР",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "additionalProperties": {"type": "array", "items": {"type": "string"}}
                                }
                            }
                        }
                    }
                }
            }
        }
    },
    "components": {
        "schemas": {
            "ProcessStartRequest": {
                "type": "object",
                "properties": {
                    "batch_ref": {"type": "string"},
                    "report_date": {"type": "string", "format": "date"}
                },
                "required": ["report_date"]
            },
            "ProcessStartResponse": {
                "type": "object",
                "properties": {
                    "process_id": {"type": "string", "format": "uuid"},
                    "batch_ref": {"type": "string"},
                    "report_date": {"type": "string", "format": "date"},
                    "status": {"type": "string"},
                    "timestamp": {"type": "string", "format": "date-time"}
                }
            },
            "HealthResponse": {
                "type": "object",
                "properties": {
                    "status": {"type": "string"},
                    "timestamp": {"type": "string", "format": "date-time"},
                    "version": {"type": "string"},
                    "service": {"type": "string"}
                }
            }
        }
    }
}
