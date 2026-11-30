"""API smoke and ledger-behaviour tests for Bol Khata."""
import os
import importlib
from pathlib import Path
from fastapi.testclient import TestClient

# Keep tests isolated from the developer's normal ledger database.
TEST_DB = Path(__file__).parent / 'test_bolkhata.db'
os.environ['DATABASE_PATH'] = str(TEST_DB)
if TEST_DB.exists():
    TEST_DB.unlink()
main = importlib.import_module('app.main')
client = TestClient(main.app)


def setup_function():
    if TEST_DB.exists():
        TEST_DB.unlink()
    main.initialize()


def teardown_module():
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_health_check():
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'ok'


def test_dashboard_has_demo_customers():
    response = client.get('/api/dashboard')
    assert response.status_code == 200
    payload = response.json()
    assert len(payload['customers']) >= 3
    assert payload['outstanding'] == 1300


def test_create_customer_and_credit_entry():
    customer = client.post('/api/customers', json={'name': 'Test Customer', 'phone': '12345'})
    assert customer.status_code == 200
    customer_id = customer.json()['id']
    entry = client.post('/api/transactions', json={
        'customer_id': customer_id, 'kind': 'credit', 'amount': 750, 'note': 'Test purchase'
    })
    assert entry.status_code == 200
    detail = client.get(f'/api/customers/{customer_id}').json()
    assert detail['balance'] == 750
    assert len(detail['transactions']) == 1


def test_repayment_reduces_balance():
    customer_id = next(c['id'] for c in client.get('/api/dashboard').json()['customers'] if c['name'] == 'Ramesh Patil')
    credit = client.post('/api/transactions', json={
        'customer_id': customer_id, 'kind': 'credit', 'amount': 100, 'note': 'Test credit'
    })
    assert credit.status_code == 200
    payment = client.post('/api/transactions', json={
        'customer_id': customer_id, 'kind': 'payment', 'amount': 50, 'note': 'Part payment'
    })
    assert payment.status_code == 200
    assert client.get(f'/api/customers/{customer_id}').json()['balance'] == 550


def test_payment_cannot_exceed_balance():
    customer_id = next(c['id'] for c in client.get('/api/dashboard').json()['customers'] if c['name'] == 'Ramesh Patil')
    response = client.post('/api/transactions', json={
        'customer_id': customer_id, 'kind': 'payment', 'amount': 999999, 'note': 'Too much'
    })
    assert response.status_code == 400


def test_unknown_customer_returns_404():
    response = client.get('/api/customers/999999')
    assert response.status_code == 404


def test_invalid_transaction_kind_is_rejected():
    customer_id = next(c['id'] for c in client.get('/api/dashboard').json()['customers'] if c['name'] == 'Ramesh Patil')
    response = client.post('/api/transactions', json={
        'customer_id': customer_id, 'kind': 'refund', 'amount': 10
    })
    assert response.status_code == 400
