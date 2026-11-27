from calendar import monthrange
from datetime import date, timedelta
from functools import wraps
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import secrets
import sqlite3
from urllib.error import URLError

from dotenv import load_dotenv
from flask import (Flask, abort, flash, jsonify, redirect, render_template, request,
                   session, url_for, Response, send_from_directory)
from auth import firebase_identity
from bank_api import BANKS, DATA, csv_rows, mock_transactions
from calculations import breakdown, paise, period, range_rows, shift, summary
from categorisation import CATEGORIES, categorise
from database import close_db, db, init_db

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
METHODS = ['Cash', 'UPI', 'Card', 'Bank Transfer']
INTENTS = ['Unclassified', 'Essential', 'Discretionary']
PAGES = {
    'dashboard': ('Overview','◈'), 'transactions': ('Transactions','⇄'),
    'accounts': ('Accounts','▥'), 'budget': ('Budgets','◔'),
    'savings': ('Savings goals','◎'), 'analytics': ('Analytics','▥'),
    'bills': ('Bills & subscriptions','▤'), 'impact': ('PennyImpact','✦'),
    'profile': ('Settings','⚙')
}

def saved_secret(app):
    if os.getenv('SECRET_KEY'):
        return os.environ['SECRET_KEY']
    folder = Path(app.instance_path)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'session.key'
    try:
        with path.open('x', encoding='ascii') as stream:
            stream.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text(encoding='ascii')

def identity_required(handler):
    @wraps(handler)
    def protected(*args, **kwargs):
        if not session.get('uid'):
            if request.path.startswith('/api/'):
                abort(401, 'Sign in to continue.')
            return redirect(url_for('login'))
        return handler(*args, **kwargs)
    return protected

def user():
    return session['uid']

def rows(table):
    return [dict(row) for row in db().execute(f'SELECT * FROM {table} WHERE user=?', (user(),))]

def required(data, key, limit=100):
    value = str(data.get(key) or '').strip()
    if not value or len(value) > limit:
        raise ValueError(f'Enter a valid {key} (up to {limit} characters).')
    return value

def select(data, key, options):
    value = data.get(key)
    if value not in options:
        raise ValueError(f'Choose a valid {key}.')
    return value

def iso(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.year < 1900 or parsed.year > 2199:
            raise ValueError
        return parsed.isoformat()
    except (ValueError, TypeError):
        raise ValueError('Choose a valid date between 1900 and 2199.') from None

def categories():
    return CATEGORIES + [r['name'] for r in rows('categories')]

def transaction(data):
    name = required(data, 'name')
    kind = select(data,'kind',['Expense','Income','Transfer'])
    notes = str(data.get('notes') or '').strip()[:500]
    category = data.get('category')
    if kind != 'Expense' or not category or category == 'Auto':
        category = categorise(name, notes, kind)
    if category not in categories() or (kind == 'Expense' and category in ('Income','Transfer')):
        raise ValueError('Choose a spending category.')
    return dict(name=name, kind=kind, notes=notes, category=category,
                date=iso(data.get('date')), amount=paise(data.get('amount')),
                method=select(data,'method',METHODS),
                intent=select({'intent': data.get('intent') or 'Unclassified'},'intent',INTENTS)
                if kind == 'Expense' else 'Unclassified')

def write(table, fields, item=None, ignore=False):
    # Only server-defined table and column names enter SQL strings. Values stay separate.
    if item is not None:
        clause = ','.join(f'{key}=?' for key in fields)
        result = db().execute(f'UPDATE {table} SET {clause} WHERE id=? AND user=?',
                              (*fields.values(), item, user()))
        if not result.rowcount:
            abort(404, 'Record was not found.')
        return result.rowcount
    values = {'user':user(), **fields}
    operation = 'INSERT OR IGNORE' if ignore else 'INSERT'
    return db().execute(
        f'{operation} INTO {table} ({",".join(values)}) VALUES ({",".join("?" for _ in values)})',
        tuple(values.values())).rowcount

def owned(table, item):
    record = db().execute(f'SELECT * FROM {table} WHERE id=? AND user=?', (item,user())).fetchone()
    if not record:
        abort(404, 'Record was not found.')
    return dict(record)

def filtered(query):
    result = rows('transactions')
    if query.get('account'):
        account = owned('accounts',int(query['account']))
        prefix = f"bank:{account['id']}:"
        result = [r for r in result if (r['source'] or '').startswith(prefix)]
    for key in ('category','kind','method'):
        if query.get(key):
            result = [row for row in result if row[key] == query[key]]
    for key, comparator in [('start', lambda a,b:a>=b), ('end', lambda a,b:a<=b)]:
        if query.get(key):
            boundary = iso(query[key])
            result = [row for row in result if comparator(row['date'], boundary)]
    for key, comparator in [('min', lambda a,b:a>=b), ('max', lambda a,b:a<=b)]:
        if query.get(key):
            boundary = paise(query[key], True)
            result = [row for row in result if comparator(row['amount'], boundary)]
    search = query.get('q','').casefold()
    result = [row for row in result if search in f"{row['name']} {row['notes']}".casefold()]
    sort = query.get('sort')
    key = 'amount' if sort in ('highest','lowest') else 'date'
    return sorted(result, key=lambda r:(r[key],r['id']), reverse=sort not in ('oldest','lowest'))

def account_views():
    transactions = rows('transactions')
    accounts = rows('accounts')
    for account in accounts:
        prefix = f"bank:{account['id']}:"
        linked = [r for r in transactions if (r['source'] or '').startswith(prefix)]
        account['linked_count'] = len(linked)
        account['estimated_balance'] = account['balance'] + summary(linked)['savings']
    return accounts

def budget_rows(month, expenses):
    values = []
    for row in rows('budgets'):
        if row['date'] != month:
            continue
        spent = sum(expenses.values()) if row['category'] == 'All spending' else expenses.get(row['category'],0)
        values.append(dict(row, spent=spent, remaining=row['amount']-spent,
                           pct=round(spent/row['amount']*100,1),
                           status='Exceeded' if spent>row['amount'] else 'Near limit' if spent*5>=row['amount']*4 else 'On track'))
    return values

def goals():
    today = date.today()
    result = []
    for row in rows('savings_goals'):
        end = date.fromisoformat(row['date'])
        months = max(1, (end.year-today.year)*12 + end.month-today.month + 1)
        remaining = max(0,row['amount']-row['saved'])
        result.append(dict(row, remaining=remaining, monthly=(remaining+months-1)//months,
                           pct=round(row['saved']/row['amount']*100,1)))
    return result

def bills_data():
    return sorted(rows('bills'), key=lambda row:(row['paid'],row['date']))

def subscription_cost(bills):
    factors = {'Weekly':52/12,'Monthly':1,'Yearly':1/12,'Once':0}
    return round(sum(row['amount']*factors[row['frequency']] for row in bills if row['kind']=='Subscription'))

def analytics(month, scope='month', category=''):
    if scope not in ('week','month','year'):
        raise ValueError('Choose a valid chart range.')
    if category and category not in categories():
        raise ValueError('Choose a valid category.')
    all_rows = rows('transactions')
    selection = range_rows(all_rows,month,scope)
    if category:
        selection = [r for r in selection if r['category']==category]
    start = date.fromisoformat(month+'-01')
    if scope == 'year':
        keys = [shift(start.replace(month=1),i).isoformat()[:7] for i in range(12)]
    elif scope == 'week':
        end = min(date.today(), shift(start,1)-timedelta(days=1)) if start <= date.today() else start
        keys = [(end-timedelta(days=i)).isoformat() for i in range(6,-1,-1)]
    else:
        keys = [start.replace(day=i).isoformat() for i in range(1,monthrange(start.year,start.month)[1]+1)]
    trends = [dict(label=key, **summary([r for r in selection if r['date'].startswith(key)])) for key in keys]
    monthly = breakdown(range_rows(all_rows,month,'month'))
    budgets = budget_rows(month,monthly)
    if category:
        budgets = [row for row in budgets if row['category']==category]
    chosen = next((r for r in budgets if r['category']=='All spending'), budgets[0] if budgets else None)
    return dict(totals=summary(selection), categories=breakdown(selection), trends=trends, budget=chosen)

def dashboard(month):
    all_rows = filtered({})
    current = range_rows(all_rows,month,'month')
    first = date.fromisoformat(month+'-01')
    today = date.today()
    previous = shift(first,-1).isoformat()[:7]
    totals = summary(current)
    prior = summary(range_rows(all_rows,previous,'month'))
    category = breakdown(current)
    budgets = budget_rows(month,category)
    overall = next((r for r in budgets if r['category']=='All spending'),None)
    bills = bills_data()
    upcoming = [r for r in bills if not r['paid'] and r['date'] <= (today+timedelta(days=7)).isoformat()]
    savings = goals()
    notices = [f"{r['category']} is at {r['pct']}% of budget." for r in budgets if r['status']!='On track']
    notices += [f"{r['name']} • due {r['date']}" for r in upcoming]
    notices += [f"{r['name']} reached its savings target." for r in savings if not r['remaining']]
    elapsed = max(0,min((today-first).days+1, monthrange(first.year,first.month)[1]))
    opening = sum(r['balance'] for r in rows('accounts') if r['active'])
    available = opening + summary(all_rows)['savings']
    return dict(**totals, monthly=totals, previous=prior, available=available,
                average=round(totals['expenses']/elapsed) if elapsed else 0,
                remaining=overall['remaining'] if overall else None, recent=current[:5],
                top=next(iter(category),None), categories=category, budgets=budgets, goals=savings,
                notices=notices, upcoming=upcoming, subscriptions=subscription_cost(bills),
                habits=breakdown(current,'intent'), trend=[
                    dict(label=m, **summary(range_rows(all_rows,m,'month')))
                    for m in [shift(first,i).isoformat()[:7] for i in range(-5,1)]
                ])

def demo():
    uid = session.get('demo_uid') or 'demo:' + secrets.token_hex(18)
    session['demo_uid'] = uid
    session['uid'] = uid
    session.permanent = True
    inserted = db().execute('INSERT OR IGNORE INTO users VALUES(?,?,?)',
                            (uid,'Alex','alex@example.test')).rowcount
    if inserted:
        today = date.today()
        for offset in range(-5,1):
            month = shift(today.replace(day=1),offset)
            examples = [('Campus allowance', '13000','Income','Bank Transfer','Unclassified'),
                        ('Canteen lunch',str(560+offset*35),'Expense','UPI','Essential'),
                        ('Campus rent','4500','Expense','Bank Transfer','Essential'),
                        ('City Metro','650','Expense','UPI','Essential'),
                        ('Spotify','149','Expense','Card','Discretionary'),
                        ('Amazon supplies',str(1240+offset*55),'Expense','UPI','Discretionary'),
                        ('Grocery market','1420','Expense','Cash','Essential')]
            for index,(name,amount,kind,method,intent) in enumerate(examples):
                when = month.replace(day=min(index+1,today.day) if offset==0 else index+1)
                write('transactions',transaction(dict(name=name,amount=amount,kind=kind,method=method,
                                                       intent=intent,date=when.isoformat())))
        month = today.isoformat()[:7]
        write('budgets',dict(amount=1000000,date=month,category='All spending'))
        write('budgets',dict(amount=150000,date=month,category='Shopping'))
        write('savings_goals',dict(name='Campus trip',amount=800000,saved=320000,date=shift(today,3).isoformat()))
        write('bills',dict(name='Spotify',kind='Subscription',amount=14900,date=(today+timedelta(days=4)).isoformat(),frequency='Monthly'))
    db().commit()

def csv_export(month):
    output=io.StringIO(newline='')
    writer=csv.writer(output)
    writer.writerow(['date','amount','kind','name','method','category','intent','notes'])
    for row in range_rows(filtered({}),month,'month'):
        values=[row['date'],f"{row['amount']/100:.2f}",row['kind'],row['name'],
                row['method'],row['category'],row['intent'],row['notes']]
        writer.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n')) else v for v in values])
    return Response(output.getvalue(),mimetype='text/csv',
                    headers={'Content-Disposition':f'attachment; filename=pennywise-{month}.csv'})

TABLES={'transactions':'transactions','budgets':'budgets','savings':'savings_goals','bills':'bills'}

def mutate(resource, operation, data, item):
    if resource in TABLES:
        table=TABLES[resource]
        if operation=='DELETE':
            owned(table,item)
            db().execute(f'DELETE FROM {table} WHERE id=? AND user=?',(item,user()))
        elif resource=='transactions':
            write(table,transaction(data),item)
        elif resource=='budgets':
            write(table,dict(amount=paise(data.get('amount')),date=period(data.get('date','')),
                             category=select(data,'category',['All spending']+[c for c in categories() if c not in ('Income','Transfer')])),item)
        elif resource=='savings':
            if item is not None and 'contribution' in data:
                amount=paise(data['contribution'])
                owned(table,item)
                db().execute('UPDATE savings_goals SET saved=saved+? WHERE id=? AND user=?',(amount,item,user()))
            else:
                write(table,dict(name=required(data,'name'),amount=paise(data.get('amount')),
                                 date=iso(data.get('date'))),item)
        elif 'status' in data and item is not None:
            row=owned(table,item)
            paid=select(data,'status',['Paid','Unpaid'])=='Paid'
            fields={'paid':int(paid)}
            if paid and row['frequency']!='Once':
                if not data.get('expected_date'):
                    raise ValueError('Send the current due date when paying a recurring bill.')
                due=date.fromisoformat(row['date'])
                if row['frequency']=='Weekly':
                    due+=timedelta(days=7)
                else:
                    due=shift(due,1 if row['frequency']=='Monthly' else 12)
                fields={'paid':0,'date':due.isoformat()}
            # Compare the displayed due date so retrying payment cannot advance an extra occurrence.
            if data.get('expected_date') and data['expected_date'] != row['date']:
                raise ValueError('This bill already changed. Refresh and try again.')
            if not db().execute(
                f"UPDATE bills SET {','.join(k+'=?' for k in fields)} WHERE id=? AND user=? AND date=? AND paid=?",
                (*fields.values(),item,user(),row['date'],row['paid'])
            ).rowcount:
                raise ValueError('This bill already changed. Refresh and try again.')
        else:
            write(table,dict(name=required(data,'name'),amount=paise(data.get('amount')),
                             date=iso(data.get('date')),kind=select(data,'kind',['Bill','Subscription']),
                             frequency=select(data,'frequency',['Once','Weekly','Monthly','Yearly'])),item)
        return 'Saved.' if operation!='DELETE' else 'Deleted.'
    if resource=='categories':
        name=required(data,'name',35)
        if name.casefold() in {r.casefold() for r in categories()+['Auto','All spending']}:
            raise ValueError('That category already exists or is reserved.')
        db().execute('INSERT INTO categories VALUES(?,?)',(user(),name))
    elif resource=='profile':
        db().execute('UPDATE users SET name=? WHERE id=?',(required(data,'name'),user()))
    elif resource=='bank/connect':
        name=select(data,'name',list(BANKS))
        db().execute('INSERT INTO accounts(user,name,balance) VALUES(?,?,?) '
                     'ON CONFLICT(user,name) DO UPDATE SET active=1',(user(),name,BANKS[name][1]))
    elif resource=='bank/disconnect':
        write('accounts',{'active':0},int(data.get('account',0)))
    elif resource in ('bank/sync','bank/import'):
        if resource=='bank/sync':
            account=owned('accounts',int(data.get('account',0)))
            if not account['active']:
                raise ValueError('Reconnect this demo account before syncing.')
            incoming=mock_transactions()
            namespace=f"bank:{account['id']}:"
        else:
            incoming=csv_rows(request.files.get('statement'))
            namespace='csv:'
        added=duplicates=skipped=0
        invalid_lines=[]
        for line,raw in enumerate(incoming,2):
            try:
                record=transaction(raw)
            except ValueError:
                skipped+=1
                invalid_lines.append(str(line))
                continue
            signature=[record[key] for key in ('date','amount','name','kind','method')]
            reference=str(raw.get('ref') or '').strip()[:150]
            source=namespace+(reference or hashlib.sha256(json.dumps(signature).encode()).hexdigest())
            inserted=write('transactions',dict(record,source=source),ignore=True)
            added+=inserted
            duplicates+=1-inserted
        detail=f" Invalid CSV lines: {', '.join(invalid_lines[:8])}." if skipped and resource=='bank/import' else ''
        return f'Imported {added}. Duplicates {duplicates}. Invalid rows {skipped}.{detail}'
    else:
        abort(404)
    return 'Saved.'

def create_app(settings=None):
    app=Flask(__name__)
    app.config.update(DATABASE=os.getenv('DATABASE_PATH') or str(ROOT/'instance'/'pennywise.sqlite3'),
                      DEMO=os.getenv('DEMO_ENABLED','1')=='1',MAX_CONTENT_LENGTH=1024*1024,
                      PERMANENT_SESSION_LIFETIME=timedelta(days=7), SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE')=='1')
    app.config.update(settings or {})
    if not app.config['SECRET_KEY']:
        app.secret_key=saved_secret(app)
    firebase={key:os.getenv(env,'') for key,env in {
        'apiKey':'FIREBASE_API_KEY','authDomain':'FIREBASE_AUTH_DOMAIN','projectId':'FIREBASE_PROJECT_ID',
        'appId':'FIREBASE_APP_ID'}.items()}
    enabled=all(firebase.values())
    app.teardown_appcontext(close_db)

    @app.cli.command('init-db')
    def init_command():
        init_db()
        print('PENNYWISE database ready.')

    with app.app_context():
        init_db()

    @app.template_filter('money')
    def money(value):
        if value is None:
            return '—'
        whole, cents=divmod(abs(value),100)
        s=str(whole)
        tail=s[-3:]
        rest=s[:-3]
        while rest:
            tail=rest[-2:]+','+tail
            rest=rest[:-2]
        return ('−' if value<0 else '')+'₹'+tail+(f'.{cents:02}' if cents else '')

    @app.context_processor
    def context():
        uid=session.get('uid')
        person=db().execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone() if uid else None
        return dict(nav=PAGES, person=person, demo_mode=bool(uid and uid.startswith('demo:')),
                    csrf=session.setdefault('csrf',secrets.token_hex(24)), today=date.today().isoformat())

    @app.before_request
    def csrf_check():
        if request.method in ('POST','PUT','DELETE','PATCH'):
            token=request.headers.get('X-CSRF-Token') or request.form.get('csrf','')
            if not session.get('csrf') or not secrets.compare_digest(session['csrf'],token):
                abort(403,'Refresh the page and try again.')

    @app.after_request
    def response_headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
        if request.endpoint!='static':
            response.headers['Cache-Control']='no-store'
        return response

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error_page(error):
        message='The upload exceeds 1 MB.' if error.code==413 else error.description
        if request.path.startswith('/api/') or request.is_json:
            return jsonify(error=message),error.code
        return render_template('error.html',message=message,page=''),error.code

    @app.get('/')
    def home():
        return render_template('index.html',page='home',demo_enabled=app.config['DEMO'])

    @app.get('/login')
    def login():
        return render_template('login.html',page='login',firebase=firebase if enabled else None,
                               demo_enabled=app.config['DEMO'])

    @app.post('/auth/demo')
    def demo_login():
        if not app.config['DEMO']:
            abort(404)
        demo()
        session['csrf']=secrets.token_hex(24)
        return redirect(url_for('page_view',page='dashboard'))

    @app.post('/auth/firebase')
    def firebase_login():
        if not enabled:
            abort(404)
        try:
            data=request.get_json(silent=True) or {}
            if not isinstance(data,dict):
                raise ValueError('Send a sign-in token.')
            token=required(data,'token',10000)
            uid,name,email=firebase_identity(token,firebase['apiKey'],firebase['projectId'])
        except ValueError as error:
            return jsonify(error=str(error)),400
        except (URLError,TimeoutError,KeyError,IndexError):
            return jsonify(error='Firebase could not verify this sign-in. Check the configuration and try again.'),401
        db().execute('INSERT INTO users VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email',(uid,name,email))
        db().commit()
        demo_uid=session.get('demo_uid')
        session.clear()
        session.update(uid=uid,csrf=secrets.token_hex(24))
        if demo_uid:
            session['demo_uid']=demo_uid
        session.permanent=True
        return jsonify(url=url_for('page_view',page='dashboard'))

    @app.post('/auth/logout')
    def logout():
        demo_uid=session.get('demo_uid')
        session.clear()
        if demo_uid:
            session['demo_uid']=demo_uid
        return redirect(url_for('home'))

    @app.get('/<page>')
    @identity_required
    def page_view(page):
        if page not in PAGES:
            abort(404)
        try:
            month=period(request.args.get('month',date.today().isoformat()[:7]))
            scope=request.args.get('scope','month')
            if scope not in ('week','month','year'):
                raise ValueError('Choose a valid chart range.')
            snapshot=dashboard(month)
            extra={}
            if page=='transactions':
                extra['transactions']=filtered(request.args)
            if page=='analytics':
                extra['charts']=analytics(month,scope,request.args.get('category',''))
            return render_template(page+'.html',page=page,month=month,scope=scope,d=snapshot,
                                   categories=categories(),methods=METHODS,intents=INTENTS,
                                   bills=bills_data() if page=='bills' else [],
                                   accounts=account_views() if page=='accounts' else [],
                                   banks=BANKS,**extra)
        except ValueError as error:
            abort(400,str(error))

    @app.get('/sample-statement')
    def sample():
        return send_from_directory(DATA,'sample_transactions.csv',as_attachment=True)

    @app.get('/reports')
    @identity_required
    def report():
        try:
            month=period(request.args.get('month',date.today().isoformat()[:7]))
        except ValueError:
            abort(400,'Choose a valid month.')
        if request.args.get('format')=='csv':
            return csv_export(month)
        return render_template('report.html',page='reports',month=month,d=dashboard(month))

    @app.route('/api/<path:resource>',methods=['GET','POST','PUT','DELETE'])
    @identity_required
    def api(resource):
        item=None
        base,_,suffix=resource.rpartition('/')
        if base in TABLES and suffix.isascii() and suffix.isdigit():
            resource,item=base,int(suffix)
        if request.method=='GET':
            try:
                month=period(request.args.get('month',date.today().isoformat()[:7]))
                if resource=='transactions':
                    return jsonify(owned(TABLES[resource],item) if item is not None else filtered(request.args))
                if resource=='analytics':
                    return jsonify(analytics(month,request.args.get('scope','month'),request.args.get('category','')))
                if resource=='dashboard':
                    return jsonify(dashboard(month))
                if resource=='budgets':
                    return jsonify(budget_rows(month,breakdown(range_rows(rows('transactions'),month,'month'))))
                if resource=='savings':
                    return jsonify(goals())
                if resource=='bills':
                    return jsonify(bills_data())
                if resource=='bank/accounts':
                    return jsonify(account_views())
                if resource=='bank/feed':
                    account=owned('accounts',int(request.args.get('account','0')))
                    if not account['active']:
                        abort(400,'Reconnect this demo account before previewing its feed.')
                    return jsonify(mock_transactions())
                if resource=='reports':
                    return csv_export(month)
                abort(404)
            except ValueError as error:
                abort(400,str(error))
        data=request.get_json(silent=True) if request.is_json else request.form
        if not hasattr(data,'get'):
            abort(400,'Send a JSON object or a form.')
        operation=request.method if request.is_json or request.method!='POST' else data.get('_method','POST')
        fallback={'transactions':'transactions','budgets':'budget','savings':'savings','bills':'bills',
                  'categories':'transactions','profile':'profile'}.get(resource,'accounts')
        try:
            if operation not in ('POST','PUT','DELETE') or ((operation in ('PUT','DELETE')) != (item is not None)):
                raise ValueError('This action needs a matching record and method.')
            message=mutate(resource,operation,data,item)
            db().commit()
        except (ValueError,TypeError,sqlite3.IntegrityError) as error:
            db().rollback()
            message='A record with the same details already exists.' if isinstance(error,sqlite3.IntegrityError) else str(error)
            if request.is_json or request.method!='POST':
                return jsonify(error=message),400
            flash(message,'error')
        else:
            if request.is_json or request.method!='POST':
                return jsonify(message=message)
            flash(message,'success')
        month=data.get('view_month')
        return redirect(url_for('page_view',page=fallback,month=month) if month else url_for('page_view',page=fallback))

    return app

app=create_app()

if __name__=='__main__':
    app.run()
