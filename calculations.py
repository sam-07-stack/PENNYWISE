from collections import defaultdict
from datetime import date, timedelta
from calendar import monthrange
from decimal import Decimal, InvalidOperation

def paise(value, allow_zero=False):
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < (0 if allow_zero else Decimal('.01')):
            raise ValueError
        if number > 100000000 or number * 100 != int(number * 100):
            raise ValueError
        return int(number * 100)
    except (InvalidOperation, ValueError, OverflowError):
        raise ValueError('Enter a valid amount up to ₹10 crore with at most two decimal places.') from None

def period(value):
    if not isinstance(value, str) or len(value) != 7:
        raise ValueError('Choose a valid month.')
    result = date.fromisoformat(value + '-01')
    if not 1900 <= result.year <= 2199:
        raise ValueError('Choose a month between 1900 and 2199.')
    return result.isoformat()[:7]

def shift(day, months):
    year, index = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, index + 1, min(day.day, monthrange(year, index + 1)[1]))

def summary(rows):
    income = sum(row['amount'] for row in rows if row['kind'] == 'Income')
    expenses = sum(row['amount'] for row in rows if row['kind'] == 'Expense')
    savings = income - expenses
    return dict(income=income, expenses=expenses, savings=savings,
                rate=round(savings / income * 100, 1) if income else None)

def breakdown(rows, key='category'):
    totals = defaultdict(int)
    for row in rows:
        if row['kind'] == 'Expense':
            totals[row[key]] += row['amount']
    return dict(sorted(totals.items(), key=lambda item: -item[1]))

def range_rows(rows, month, scope):
    start = date.fromisoformat(month + '-01')
    if scope == 'year':
        start = start.replace(month=1)
        end = shift(start, 12)
    elif scope == 'week':
        end = (min(date.today(), shift(start, 1)-timedelta(days=1))
               if start <= date.today() else start) + timedelta(days=1)
        start = end - timedelta(days=7)
    else:
        end = shift(start, 1)
    return [r for r in rows if start.isoformat() <= r['date'] < end.isoformat()]
