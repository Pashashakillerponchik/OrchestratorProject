import { useState } from 'react';

// Выпадающий список с мультивыбором (Table / Type в Process Details)
export default function MultiSelect({ label, values, selected, onChange, describe }) {
  const [open, setOpen] = useState(false);
  const all = values.length;
  const sel = selected.length;
  let text;
  if (sel === 0) text = 'ничего не выбрано';
  else if (sel === all) text = 'Все';
  else text = `${sel} из ${all}`;

  const toggleValue = (v) => {
    onChange(selected.includes(v) ? selected.filter((x) => x !== v) : [...selected, v]);
  };

  return (
    <div className={`ms${open ? ' open' : ''}`}>
      <button type="button" className="ms-btn" onClick={() => setOpen(!open)}>
        {label}: {text}
      </button>
      <div className="ms-panel">
        {values.map((v) => (
          <label key={v}>
            <input type="checkbox" checked={selected.includes(v)} onChange={() => toggleValue(v)} /> {v}
            {describe && describe(v) !== v && <span style={{ color: '#666' }}> — {describe(v)}</span>}
          </label>
        ))}
        <div className="ms-actions">
          <button type="button" onClick={() => onChange([...values])}>Выбрать все</button>
          <button type="button" onClick={() => onChange([])}>Сбросить</button>
        </div>
      </div>
    </div>
  );
}
