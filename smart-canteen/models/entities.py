from datetime import datetime
from .database import db

class User(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(100),nullable=False); email=db.Column(db.String(120),unique=True,nullable=False,index=True); password_hash=db.Column(db.String(255),nullable=False); role=db.Column(db.String(20),nullable=False,default='staff')
class FoodItem(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(100),unique=True,nullable=False); category=db.Column(db.String(50),nullable=False); price=db.Column(db.Float,nullable=False); minimum_stock=db.Column(db.Integer,nullable=False); maximum_stock=db.Column(db.Integer,nullable=False); preparation_time=db.Column(db.Integer,default=15); active=db.Column(db.Boolean,default=True)
class Inventory(db.Model):
    id=db.Column(db.Integer,primary_key=True); food_item_id=db.Column(db.Integer,db.ForeignKey('food_item.id'),unique=True,nullable=False); current_quantity=db.Column(db.Integer,nullable=False,default=0); food=db.relationship('FoodItem',backref=db.backref('inventory',uselist=False,cascade='all, delete-orphan'))
class Sale(db.Model):
    id=db.Column(db.Integer,primary_key=True); food_item_id=db.Column(db.Integer,db.ForeignKey('food_item.id'),nullable=False,index=True); date=db.Column(db.Date,nullable=False,index=True); quantity_sold=db.Column(db.Integer,nullable=False); revenue=db.Column(db.Float,nullable=False); holiday=db.Column(db.Boolean,default=False); exam_day=db.Column(db.Boolean,default=False); special_event=db.Column(db.Boolean,default=False); weather=db.Column(db.String(20),default='Clear'); temperature=db.Column(db.Float,default=30); prepared_quantity=db.Column(db.Integer,nullable=False); food=db.relationship('FoodItem',backref=db.backref('sales',lazy=True)); __table_args__=(db.UniqueConstraint('food_item_id','date',name='sale_per_day'),)
class Prediction(db.Model):
    id=db.Column(db.Integer,primary_key=True); food_item_id=db.Column(db.Integer,db.ForeignKey('food_item.id'),nullable=False); prediction_date=db.Column(db.Date,nullable=False); predicted_quantity=db.Column(db.Integer,nullable=False); recommended_quantity=db.Column(db.Integer,nullable=False); model_name=db.Column(db.String(80),nullable=False); food=db.relationship('FoodItem')
class ModelMetric(db.Model):
    id=db.Column(db.Integer,primary_key=True); model_name=db.Column(db.String(80),nullable=False); mae=db.Column(db.Float,nullable=False); rmse=db.Column(db.Float,nullable=False); r2=db.Column(db.Float,nullable=False); trained_at=db.Column(db.DateTime,default=datetime.utcnow)
