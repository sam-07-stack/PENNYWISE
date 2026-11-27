from pathlib import Path
from datetime import date
import csv
import io
import json

DATA = Path(__file__).with_name('data')
BANKS = {'Bluebank Demo': ('•• 1084', 1850000), 'Campus Bank Demo': ('•• 2091', 820000)}

def mock_transactions():
    rows = json.loads((DATA / 'mock_bank_data.json').read_text(encoding='utf-8'))
    today = date.today()
    return [dict(row, date=today.replace(day=min(today.day, i + 1)).isoformat())
            for i, row in enumerate(rows)]

def csv_rows(upload):
    if not upload:
        raise ValueError('Choose a CSV file to import.')
    try:
        reader = csv.DictReader(io.StringIO(upload.read().decode('utf-8-sig'), newline=''))
        if not {'date','amount','kind','name','method'}.issubset(reader.fieldnames or []):
            raise ValueError('Use the sample CSV column headings.')
        rows = list(reader)
        if len(rows) > 3000:
            raise ValueError('Upload at most 3,000 transactions per file.')
        return rows
    except (UnicodeError, csv.Error):
        raise ValueError('Upload a UTF-8 CSV file.') from None
