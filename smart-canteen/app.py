import os
from datetime import date, timedelta
import numpy as np, pandas as pd
from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from models import db, User, FoodItem, Inventory, Sale, Prediction, ModelMetric
from ml.pipeline import train, predict

app=Flask(__name__); app.config.update(SECRET_KEY=os.getenv('SECRET_KEY','change-this-development-secret'),SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL','sqlite:///smart_canteen.db'),SQLALCHEMY_TRACK_MODIFICATIONS=False,MAX_CONTENT_LENGTH=2*1024*1024); db.init_app(app)
def api_user(admin=False):
    u=User.query.get(session.get('user_id'))
    if not u:return None,jsonify(error='Please log in.'),401
    if admin and u.role!='admin':return None,jsonify(error='Admin access required.'),403
    return u,None,None
def food_out(f): return {'id':f.id,'name':f.name,'category':f.category,'price':f.price,'minimum_stock':f.minimum_stock,'maximum_stock':f.maximum_stock,'preparation_time':f.preparation_time,'active':f.active,'current_quantity':f.inventory.current_quantity if hasattr(f,'inventory') and f.inventory else 0}
def sales_frame():
    rows=db.session.query(Sale,FoodItem).join(FoodItem).order_by(Sale.date).all()
    return pd.DataFrame([{'food_item_id':s.food_item_id,'date':s.date,'quantity_sold':s.quantity_sold,'holiday':s.holiday,'exam_day':s.exam_day,'special_event':s.special_event,'weather':s.weather,'temperature':s.temperature,'category':f.category,'price':f.price} for s,f in rows])
@app.get('/')
def home(): return render_template('index.html')
@app.post('/api/login')
def login():
    d=request.get_json() or {}; u=User.query.filter_by(email=d.get('email','')).first()
    if not u or not check_password_hash(u.password_hash,d.get('password','')): return jsonify(error='Invalid email or password.'),401
    session.clear();session['user_id']=u.id;return jsonify(name=u.name,role=u.role)
app.add_url_rule('/login', 'login_public', login, methods=['POST'])
@app.post('/api/logout')
def logout(): session.clear();return jsonify(ok=True)
@app.get('/api/me')
def me():
    u,err,code=api_user(); return err if err else jsonify(name=u.name,email=u.email,role=u.role)
@app.get('/api/foods')
def foods():
    u,err,code=api_user(); return err if err else jsonify([food_out(f) for f in FoodItem.query.order_by(FoodItem.name)])
app.add_url_rule('/food-items', 'foods_public', foods, methods=['GET'])
@app.post('/api/foods')
def add_food():
    u,err,code=api_user(True)
    if err:return err
    d=request.get_json() or {}
    try:
        if not d.get('name') or float(d['price'])<=0 or int(d['minimum_stock'])<0 or int(d['maximum_stock'])<int(d['minimum_stock']): raise ValueError('Check name, price, and stock limits.')
        f=FoodItem(name=d['name'].strip(),category=d.get('category','Other'),price=float(d['price']),minimum_stock=int(d['minimum_stock']),maximum_stock=int(d['maximum_stock']),preparation_time=int(d.get('preparation_time',15)));db.session.add(f);db.session.flush();db.session.add(Inventory(food_item_id=f.id,current_quantity=int(d.get('current_quantity',0))));db.session.commit();return jsonify(food_out(f)),201
    except Exception as e: db.session.rollback();return jsonify(error='Could not add food item: '+str(e)),400
app.add_url_rule('/food-items', 'add_food_public', add_food, methods=['POST'])
@app.put('/api/foods/<int:id>')
def edit_food(id):
    u,err,code=api_user(True)
    if err:return err
    f=FoodItem.query.get_or_404(id);d=request.get_json() or {}
    for k in ['name','category','price','minimum_stock','maximum_stock','preparation_time','active']:
        if k in d:setattr(f,k,d[k])
    if 'current_quantity'in d:f.inventory.current_quantity=max(0,int(d['current_quantity']))
    db.session.commit();return jsonify(food_out(f))
app.add_url_rule('/food-items/<int:id>', 'edit_food_public', edit_food, methods=['PUT'])
@app.delete('/api/foods/<int:id>')
def delete_food(id):
    u,err,code=api_user(True)
    if err:return err
    f=FoodItem.query.get_or_404(id)
    if Sale.query.filter_by(food_item_id=id).first():return jsonify(error='Food item has sales history and cannot be deleted.'),409
    db.session.delete(f);db.session.commit();return jsonify(ok=True)
app.add_url_rule('/food-items/<int:id>', 'delete_food_public', delete_food, methods=['DELETE'])
@app.get('/api/sales')
def get_sales():
    u,err,code=api_user();
    if err:return err
    return jsonify([{'id':s.id,'date':s.date.isoformat(),'food':s.food.name,'quantity_sold':s.quantity_sold,'revenue':s.revenue,'prepared_quantity':s.prepared_quantity,'weather':s.weather} for s in Sale.query.order_by(Sale.date.desc()).limit(200)])
app.add_url_rule('/sales', 'get_sales_public', get_sales, methods=['GET'])

@app.post('/api/sales')
def add_sale():
    u,err,code=api_user(True)
    if err:return err
    d=request.get_json() or {}
    try:
        f=FoodItem.query.get_or_404(int(d['food_item_id']));dt=date.fromisoformat(str(d['date']))
        q=int(d['quantity_sold']);prepared=int(d.get('prepared_quantity',q))
        if q<0 or prepared<q:raise ValueError('Prepared quantity must be at least quantity sold.')
        if Sale.query.filter_by(food_item_id=f.id,date=dt).first():raise ValueError('A sale for this food item and date already exists.')
        sale=Sale(food_item_id=f.id,date=dt,quantity_sold=q,revenue=q*f.price,prepared_quantity=prepared,holiday=bool(d.get('holiday')),exam_day=bool(d.get('exam_day')),special_event=bool(d.get('special_event')),weather=str(d.get('weather','Clear')),temperature=float(d.get('temperature',30)))
        db.session.add(sale);db.session.commit();return jsonify(id=sale.id,date=dt.isoformat(),food=f.name,quantity_sold=q,revenue=sale.revenue),201
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400
app.add_url_rule('/sales', 'add_sale_public', add_sale, methods=['POST'])

@app.delete('/api/sales/<int:id>')
def delete_sale(id):
    u,err,code=api_user(True)
    if err:return err
    sale=Sale.query.get_or_404(id);db.session.delete(sale);db.session.commit();return jsonify(ok=True)
@app.post('/api/train')
def train_model():
    u,err,code=api_user(True)
    if err:return err
    try:
        results,best=train(sales_frame()); ModelMetric.query.delete(); [db.session.add(ModelMetric(model_name=x['model_name'],mae=x['mae'],rmse=x['rmse'],r2=x['r2'])) for x in results];db.session.commit();return jsonify(best=best,models=results)
    except Exception as e:return jsonify(error=str(e)),400
app.add_url_rule('/train-model', 'train_model_public', train_model, methods=['POST'])
@app.get('/api/metrics')
def metrics():
    u,err,code=api_user();
    if err:return err
    return jsonify([{'model_name':m.model_name,'mae':m.mae,'rmse':m.rmse,'r2':m.r2,'trained_at':m.trained_at.isoformat()} for m in ModelMetric.query.order_by(ModelMetric.mae)])
@app.post('/api/predict')
def make_prediction():
    u,err,code=api_user();
    if err:return err
    d=request.get_json() or {}
    try:
        f=FoodItem.query.get_or_404(int(d['food_item_id'])); qty,model=predict(sales_frame(),{'food_item_id':f.id,'prediction_date':d['prediction_date'],'holiday':bool(d.get('holiday')),'exam_day':bool(d.get('exam_day')),'special_event':bool(d.get('special_event')),'weather':d.get('weather','Clear'),'temperature':float(d.get('temperature',30))}); buffer=max(0,int(d.get('safety_buffer',10))); rec=qty+buffer;stock=f.inventory.current_quantity; required=max(0,rec-stock); status='Sufficient' if stock>=rec else ('Low' if stock>=qty else 'Reorder Required');p=Prediction(food_item_id=f.id,prediction_date=date.fromisoformat(d['prediction_date']),predicted_quantity=qty,recommended_quantity=rec,model_name=model);db.session.add(p);db.session.commit();return jsonify(food=f.name,predicted_demand=qty,safety_buffer=buffer,recommended_preparation=rec,current_stock=stock,additional_requirement=required,status=status,model=model)
    except Exception as e:return jsonify(error=str(e)),400
app.add_url_rule('/predict', 'predict_public', make_prediction, methods=['POST'])
@app.get('/api/dashboard')
def dashboard():
    u,err,code=api_user()
    if err:return err
    latest=Sale.query.order_by(Sale.date.desc()).first().date; rows=Sale.query.filter_by(date=latest).all(); total=sum(x.quantity_sold for x in rows); revenue=sum(x.revenue for x in rows); waste=sum(max(0,x.prepared_quantity-x.quantity_sold) for x in rows); low=sum(1 for x in FoodItem.query.all() if x.inventory.current_quantity<x.minimum_stock); top=max(rows,key=lambda x:x.quantity_sold).food.name if rows else '-'
    trend=[]
    for i in range(14):
        day=latest-timedelta(days=13-i); daily=Sale.query.filter_by(date=day).all();trend.append({'date':day.isoformat(),'sales':sum(x.quantity_sold for x in daily),'revenue':round(sum(x.revenue for x in daily),2),'waste':sum(max(0,x.prepared_quantity-x.quantity_sold) for x in daily)})
    food=[{'name':f.name,'demand':sum(s.quantity_sold for s in Sale.query.filter_by(food_item_id=f.id).all())} for f in FoodItem.query.all()]
    return jsonify(kpis={'today_sales':total,'revenue':revenue,'waste':waste,'low_stock':low,'food_items':FoodItem.query.count(),'top_item':top},trend=trend,food=food)

@app.get('/api/analytics')
def analytics():
    u,err,code=api_user()
    if err:return err
    rows=Sale.query.order_by(Sale.date).all(); by_item={}
    for s in rows:
        x=by_item.setdefault(s.food.name,{'food':s.food.name,'sales':0,'revenue':0,'waste':0})
        x['sales']+=s.quantity_sold;x['revenue']+=s.revenue;x['waste']+=max(0,s.prepared_quantity-s.quantity_sold)
    days=sorted({s.date for s in rows})
    daily=[{'date':d.isoformat(),'sales':sum(s.quantity_sold for s in rows if s.date==d),'revenue':round(sum(s.revenue for s in rows if s.date==d),2)} for d in days]
    return jsonify(items=[{**x,'revenue':round(x['revenue'],2)} for x in by_item.values()],daily=daily)
app.add_url_rule('/analytics', 'analytics_public', analytics, methods=['GET'])

@app.get('/api/waste')
def waste():
    u,err,code=api_user()
    if err:return err
    rows=Sale.query.all();prepared=sum(s.prepared_quantity for s in rows);sold=sum(s.quantity_sold for s in rows);wasted=sum(max(0,s.prepared_quantity-s.quantity_sold) for s in rows)
    by_item=[]
    for f in FoodItem.query.all():
        fs=f.sales;fp=sum(s.prepared_quantity for s in fs);fsold=sum(s.quantity_sold for s in fs)
        by_item.append({'food':f.name,'prepared':fp,'sold':fsold,'wasted':max(0,fp-fsold)})
    return jsonify(prepared=prepared,sold=sold,wasted=wasted,waste_rate=round(wasted/prepared*100,2) if prepared else 0,by_item=by_item)
app.add_url_rule('/waste', 'waste_public', waste, methods=['GET'])
@app.get('/api/inventory')
def inventory():
    u,err,code=api_user()
    if err:return err
    out=[]
    for f in FoodItem.query.all():
        hist=Sale.query.filter_by(food_item_id=f.id).order_by(Sale.date.desc()).limit(7).all(); demand=round(sum(s.quantity_sold for s in hist)/len(hist)) if hist else 0; stock=f.inventory.current_quantity; required=max(0,demand+10-stock); status='Sufficient' if stock>=demand+10 else ('Low' if stock>=demand else 'Reorder Required');out.append({'food':f.name,'current_stock':stock,'predicted_demand':demand,'required':required,'status':status})
    return jsonify(out)
app.add_url_rule('/inventory', 'inventory_public', inventory, methods=['GET'])

@app.put('/api/inventory/<int:food_item_id>')
def update_inventory(food_item_id):
    u,err,code=api_user(True)
    if err:return err
    item=FoodItem.query.get_or_404(food_item_id);d=request.get_json() or {}
    try:
        q=int(d['current_quantity'])
        if q<0:raise ValueError('Inventory cannot be negative.')
        item.inventory.current_quantity=q;db.session.commit();return jsonify(food_item_id=item.id,current_quantity=q)
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400
app.add_url_rule('/inventory/<int:food_item_id>', 'update_inventory_public', update_inventory, methods=['PUT'])
@app.post('/api/sales/upload')
def upload_sales():
    u,err,code=api_user(True)
    if err:return err
    file=request.files.get('file')
    if not file or not file.filename.endswith('.csv'):return jsonify(error='Upload a CSV file.'),400
    try:
        df=pd.read_csv(file); required={'date','food_item','quantity_sold','price'};missing=required-set(df.columns)
        if missing:return jsonify(error='Missing required columns: '+', '.join(sorted(missing))),400
        df['date']=pd.to_datetime(df.date,errors='coerce');df['quantity_sold']=pd.to_numeric(df.quantity_sold,errors='coerce');df['price']=pd.to_numeric(df.price,errors='coerce')
        if df[['date','quantity_sold','price']].isna().any().any():return jsonify(error='CSV contains invalid dates or numeric values.'),400
        if (df.quantity_sold<0).any() or (df.price<=0).any():return jsonify(error='Quantity cannot be negative and price must be positive.'),400
        count=0;skipped=0
        for _,r in df.iterrows():
            f=FoodItem.query.filter_by(name=str(r.food_item).strip()).first()
            if not f:skipped+=1;continue
            if Sale.query.filter_by(food_item_id=f.id,date=r.date.date()).first():skipped+=1;continue
            q=int(r.quantity_sold);db.session.add(Sale(food_item_id=f.id,date=r.date.date(),quantity_sold=q,revenue=q*float(r.price),holiday=bool(r.get('holiday',False)),exam_day=bool(r.get('exam_day',False)),special_event=bool(r.get('special_event',False)),weather=str(r.get('weather','Clear')),temperature=float(r.get('temperature',30)),prepared_quantity=int(r.get('prepared_quantity',q))));count+=1
        db.session.commit();return jsonify(imported=count,skipped=skipped,message='CSV validated and imported.')
    except Exception:return jsonify(error='Could not read this CSV file.'),400
@app.get('/api/report.csv')
def report():
    u,err,code=api_user()
    if err:return err
    rows=Sale.query.order_by(Sale.date.desc()).limit(100).all(); data=[{'date':x.date,'food_item':x.food.name,'actual_sales':x.quantity_sold,'predicted_demand':next((p.predicted_quantity for p in Prediction.query.filter_by(food_item_id=x.food_item_id,prediction_date=x.date).all()),''),'recommended_preparation':x.prepared_quantity,'wastage':max(0,x.prepared_quantity-x.quantity_sold),'revenue':x.revenue} for x in rows];return app.response_class(pd.DataFrame(data).to_csv(index=False),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=smart-canteen-report.csv'})

@app.get('/api/reports')
def reports():
    u,err,code=api_user()
    if err:return err
    rows=Sale.query.order_by(Sale.date.desc()).limit(100).all()
    return jsonify(rows=[{'date':s.date.isoformat(),'food_item':s.food.name,'actual_sales':s.quantity_sold,'prepared':s.prepared_quantity,'waste':max(0,s.prepared_quantity-s.quantity_sold),'revenue':round(s.revenue,2)} for s in rows],download_url='/api/report.csv')
app.add_url_rule('/reports', 'reports_public', reports, methods=['GET'])
def seed():
    """Populate an empty (or legacy user-only) database with one demo dataset.

    FoodItem is the dataset sentinel: once food has been created, this function
    never inserts another copy on a server restart.  Checking it instead of
    User also repairs databases created by older versions which inserted the
    demo accounts but failed before inserting the dashboard data.
    """
    if FoodItem.query.first():
        return

    if not User.query.filter_by(email='admin@canteen.local').first():
        db.session.add(User(name='Admin User',email='admin@canteen.local',password_hash=generate_password_hash('admin123'),role='admin'))
    if not User.query.filter_by(email='staff@canteen.local').first():
        db.session.add(User(name='Staff User',email='staff@canteen.local',password_hash=generate_password_hash('staff123'),role='staff'))
    items=[('Biryani','Lunch',150,60,250,70),('Dosa','Breakfast',55,50,200,135),('Meals','Lunch',90,70,250,150),('Samosa','Snacks',25,40,200,180),('Coffee','Beverages',25,60,250,90),('Tea','Beverages',15,60,300,210),('Juice','Beverages',45,40,180,110),('Fried Rice','Fast Food',110,50,220,125)]
    foods=[]
    for n,c,p,mx,ma,stock in items: f=FoodItem(name=n,category=c,price=p,minimum_stock=mx,maximum_stock=ma);db.session.add(f);foods.append((f,stock))
    db.session.flush();[db.session.add(Inventory(food_item_id=f.id,current_quantity=stock)) for f,stock in foods]
    # Include the current day so the dashboard's "Today's sales" KPI is
    # genuinely backed by today's seeded SQLite rows.
    rng=np.random.default_rng(42); start=date.today()-timedelta(days=149)
    for i in range(150):
        dt=start+timedelta(days=i); weekend=dt.weekday()>=5
        for j,(f,stock) in enumerate(foods):
            holiday=dt.day in (5,20); exam=dt.month in (3,8) and dt.day%9==0; event=dt.day%17==0; base=[122,108,140,165,145,180,92,110][j]; q=max(8,round(base*(1.12 if weekend else 1)*(1.18 if event else 1)*(1.10 if exam else 1)+rng.normal(0,8)));prepared=q+int(rng.integers(3,15));db.session.add(Sale(food_item_id=f.id,date=dt,quantity_sold=q,revenue=q*f.price,holiday=holiday,exam_day=exam,special_event=event,weather='Rainy' if dt.day%6==0 else 'Clear',temperature=27 if dt.day%6==0 else 32,prepared_quantity=prepared))
    # Store representative prediction and model-evaluation records as part of
    # the demo dataset.  Sales' prepared_quantity is the persistent source for
    # waste records used by /api/waste and the dashboard waste trend.
    prediction_day = date.today() + timedelta(days=1)
    for j, (f, _) in enumerate(foods):
        baseline = [122,108,140,165,145,180,92,110][j]
        predicted = int(round(baseline * (1.05 if prediction_day.weekday() >= 5 else 1)))
        db.session.add(Prediction(
            food_item_id=f.id, prediction_date=prediction_day,
            predicted_quantity=predicted, recommended_quantity=predicted + 10,
            model_name='Demo baseline',
        ))
    db.session.add_all([
        ModelMetric(model_name='Demo baseline', mae=7.84, rmse=10.62, r2=0.91),
        ModelMetric(model_name='Demo seasonal model', mae=8.37, rmse=11.28, r2=0.89),
    ])
    db.session.commit()
with app.app_context():db.create_all();seed()
if __name__=='__main__':app.run(debug=True)
