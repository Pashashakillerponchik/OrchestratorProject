#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
JSON encoder для обработки NaN и других специальных значений
"""
import json
import pandas as pd
import numpy as np
from flask import json as flask_json

class CustomJSONEncoder(flask_json.JSONEncoder):
    """Кастомный JSON encoder"""
    
    def default(self, obj):
        if isinstance(obj, (np.integer, np.floating)):
            if np.isnan(obj) or np.isinf(obj):
                return None
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif pd.isna(obj):
            return None
        return super().default(obj)

def sanitize_json_data(data):
    """Очистить данные от NaN перед JSON"""
    if isinstance(data, dict):
        return {k: sanitize_json_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_json_data(item) for item in data]
    elif pd.isna(data):
        return None
    elif isinstance(data, (np.integer, np.floating)):
        if np.isnan(data) or np.isinf(data):
            return None
        return float(data)
    return data
