import os
os.environ['DATABASE_URL']='sqlite:///:memory:'
from datetime import date
from app import app, db, seed
from models import FoodItem, Inventory, ModelMetric, Prediction, Sale, User

def client():
    app.config['TESTING']=True
    with app.app_context():
        db.drop_all();db.create_all();seed()
    return app.test_client()
def login(c): return c.post('/api/login',json={'email':'admin@canteen.local','password':'admin123'})
def test_login_and_dashboard():
    c=client(); assert login(c).status_code==200
    dashboard=c.get('/api/dashboard')
    assert dashboard.status_code==200
    payload=dashboard.get_json()
    assert payload['kpis']['today_sales'] > 0
    assert payload['kpis']['revenue'] > 0
    assert payload['kpis']['food_items'] == 8
    assert len(payload['trend']) == 14
    assert len(payload['food']) == 8
def test_food_validation():
    c=client();login(c); assert c.post('/api/foods',json={'name':'','price':-1,'minimum_stock':0,'maximum_stock':0}).status_code==400
def test_training_and_prediction():
    c=client();login(c); assert c.post('/api/train').status_code==200; assert c.post('/api/predict',json={'food_item_id':1,'prediction_date':'2030-01-02','safety_buffer':10}).status_code==200

def test_empty_database_is_seeded_once_and_all_display_apis_have_data():
    c=client()
    with app.app_context():
        assert User.query.filter_by(email='admin@canteen.local').count() == 1
        assert FoodItem.query.count() == 8
        assert Inventory.query.count() == 8
        assert Sale.query.count() >= 30 * 8
        assert max(sale.date for sale in Sale.query.all()) == date.today()
        assert Prediction.query.count() == 8
        assert ModelMetric.query.count() == 2
        counts = (FoodItem.query.count(), Inventory.query.count(), Sale.query.count(), Prediction.query.count(), ModelMetric.query.count())
        seed()
        assert counts == (FoodItem.query.count(), Inventory.query.count(), Sale.query.count(), Prediction.query.count(), ModelMetric.query.count())
    assert login(c).status_code == 200
    for path in ('/api/foods', '/api/sales', '/api/inventory', '/api/waste', '/api/metrics', '/api/analytics'):
        response = c.get(path)
        assert response.status_code == 200
        payload = response.get_json()
        assert payload
