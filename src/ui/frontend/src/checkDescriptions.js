// Короткие описания проверок для интерфейса (один короткий фрагмент, чтобы влез в строку).
// Ключ — имя проверки (chk_*), значение — что она проверяет.
export const CHECK_DESCRIPTIONS = {
  chk_date: 'Корректность дат',
  chk_decimal: 'Числа и диапазон (не меньше 0)',
  chk_inn: 'ИНН: 10 или 12 цифр',
  chk_isin: 'ISIN: формат и контрольная сумма',
  chk_lei: 'LEI: 20 символов',
  chk_not_null: 'Обязательные поля не пусты',
  chk_scd2_asof: 'Версия SCD2 действует на дату отчёта',
  chk_scd2_open: 'Версия SCD2 открыта и не удалена',
  chk_unique: 'Уникальность ключа',
  chk_currency: 'Код валюты ISO 4217',
  chk_account20: 'Счёт: 20 цифр',
  chk_bid_ask: 'Bid не выше Ask',
  chk_date_order: 'Порядок дат (начало ≤ конец)',
  chk_batch_ref: 'batch_ref одинаков в пакете',
  chk_compare_cols: 'Сравнение двух колонок',
  chk_condition_required: 'Поле обязательно по условию',
  chk_no_empty_columns: 'Колонка не полностью пустая',
  chk_error_value: 'Маркер ошибки в данных',
  chk_cross_table_consistency: 'Одна операция совпадает в разных таблицах',
  chk_report_dates: 'Одна дата отчёта на пакет',
  chk_package_completeness: 'Все обязательные таблицы загружены',
  chk_reference: 'Ссылочная целостность между таблицами',
  chk_single_value: 'Одно значение колонки (одна дата)',
  chk_regex: 'Соответствие маске (регулярное выражение)',
  chk_url: 'URL начинается с http(s)://',
  chk_mic: 'MIC: 4 буквы',
  chk_text_trim: 'Нет пробелов по краям текста',
  chk_numeric_text: 'Текстовое поле содержит число',
};

// Описание для показа; если описания нет — исходное имя проверки.
export function describeCheck(name) {
  return CHECK_DESCRIPTIONS[name] || name;
}
