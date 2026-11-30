from pathlib import Path
import sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(__import__('os').getenv('DATABASE_PATH', '/data/bolkhata.db'))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
app = FastAPI(title='Bol Khata', version='1.0.0')

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def initialize():
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS customers (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          phone TEXT DEFAULT '',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS transactions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          customer_id INTEGER NOT NULL REFERENCES customers(id),
          kind TEXT NOT NULL CHECK(kind IN ('credit','payment')),
          amount REAL NOT NULL CHECK(amount > 0),
          note TEXT DEFAULT '',
          created_at TEXT NOT NULL
        );
        ''')
        count = con.execute('SELECT COUNT(*) FROM customers').fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            for name, phone in [('Ramesh Patil','9876543210'),('Asha Sharma','9876501234'),('Imran Khan','9876512340')]:
                cur = con.execute('INSERT INTO customers(name,phone,created_at) VALUES(?,?,?)',(name,phone,now))
                cid = cur.lastrowid
                if name == 'Ramesh Patil':
                    con.execute('INSERT INTO transactions(customer_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)',(cid,'credit',500,'Grocery purchase',now))
                elif name == 'Asha Sharma':
                    con.execute('INSERT INTO transactions(customer_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)',(cid,'credit',1200,'Monthly groceries',now))
                    con.execute('INSERT INTO transactions(customer_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)',(cid,'payment',400,'Partial repayment',now))

class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    phone: str = Field(default='', max_length=20)

class TransactionIn(BaseModel):
    customer_id: int
    kind: str
    amount: float = Field(gt=0, le=10000000)
    note: str = Field(default='', max_length=200)

@app.on_event('startup')
def startup():
    initialize()

@app.get('/api/health')
def health():
    return {'status':'ok','app':'Bol Khata'}

@app.get('/api/dashboard')
def dashboard():
    with db() as con:
        customers = con.execute('''SELECT c.id,c.name,c.phone,
          COALESCE(SUM(CASE WHEN t.kind='credit' THEN t.amount ELSE -t.amount END),0) AS balance
          FROM customers c LEFT JOIN transactions t ON t.customer_id=c.id
          GROUP BY c.id ORDER BY c.name COLLATE NOCASE''').fetchall()
        totals = con.execute('''SELECT
          COALESCE(SUM(CASE WHEN kind='credit' THEN amount ELSE 0 END),0) AS credit,
          COALESCE(SUM(CASE WHEN kind='payment' THEN amount ELSE 0 END),0) AS payments,
          COUNT(*) AS entries FROM transactions''').fetchone()
        return {'customers':[dict(x) for x in customers], 'summary':dict(totals),
                'outstanding':round(sum(max(0,x['balance']) for x in customers),2)}

@app.post('/api/customers')
def add_customer(payload: CustomerIn):
    name = payload.name.strip()
    if not name:
        raise HTTPException(400,'Customer name is required')
    with db() as con:
        cur = con.execute('INSERT INTO customers(name,phone,created_at) VALUES(?,?,?)',
                          (name,payload.phone.strip(),datetime.now(timezone.utc).isoformat()))
        return {'id':cur.lastrowid,'name':name,'phone':payload.phone}

@app.get('/api/customers/{customer_id}')
def customer_detail(customer_id: int):
    with db() as con:
        customer = con.execute('SELECT * FROM customers WHERE id=?',(customer_id,)).fetchone()
        if not customer:
            raise HTTPException(404,'Customer not found')
        tx = con.execute('SELECT * FROM transactions WHERE customer_id=? ORDER BY id DESC',(customer_id,)).fetchall()
        balance = sum(x['amount'] if x['kind']=='credit' else -x['amount'] for x in tx)
        return {'customer':dict(customer),'transactions':[dict(x) for x in tx],'balance':round(balance,2)}

@app.post('/api/transactions')
def add_transaction(payload: TransactionIn):
    if payload.kind not in ('credit','payment'):
        raise HTTPException(400,'Type must be credit or payment')
    with db() as con:
        customer = con.execute('SELECT id FROM customers WHERE id=?',(payload.customer_id,)).fetchone()
        if not customer:
            raise HTTPException(404,'Customer not found')
        cur_balance = con.execute('''SELECT COALESCE(SUM(CASE WHEN kind='credit' THEN amount ELSE -amount END),0)
                                     FROM transactions WHERE customer_id=?''',(payload.customer_id,)).fetchone()[0]
        if payload.kind == 'payment' and payload.amount > cur_balance:
            raise HTTPException(400,'Payment cannot exceed the current outstanding balance')
        cur = con.execute('INSERT INTO transactions(customer_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)',
            (payload.customer_id,payload.kind,round(payload.amount,2),payload.note.strip(),datetime.now(timezone.utc).isoformat()))
        return {'id':cur.lastrowid,'message':'Transaction saved successfully'}

@app.get('/api/transactions')
def transactions():
    with db() as con:
        rows = con.execute('''SELECT t.*,c.name AS customer_name FROM transactions t
                              JOIN customers c ON c.id=t.customer_id ORDER BY t.id DESC LIMIT 100''').fetchall()
        return [dict(x) for x in rows]

@app.get('/', response_class=HTMLResponse)
def home():
    return (ROOT/'static'/'index.html').read_text(encoding='utf-8')

app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')
