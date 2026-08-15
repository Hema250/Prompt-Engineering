"""Time-aware demand training and prediction utilities."""
from pathlib import Path
import joblib, numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT=Path(__file__).resolve().parents[1]; MODEL=ROOT/'saved_models'/'demand_model.joblib'
FEATURES=['day','month','dow','weekend','lag_1','lag_7','mean_3','mean_7','holiday','exam_day','special_event','weather','temperature','category','price']
def make_features(frame):
    df=frame.copy(); df['date']=pd.to_datetime(df['date']); df=df.sort_values(['food_item_id','date'])
    df['day']=df.date.dt.day; df['month']=df.date.dt.month; df['dow']=df.date.dt.dayofweek; df['weekend']=(df.dow>=5).astype(int)
    g=df.groupby('food_item_id')['quantity_sold']; df['lag_1']=g.shift(1); df['lag_7']=g.shift(7); df['mean_3']=g.transform(lambda x:x.shift(1).rolling(3,min_periods=1).mean()); df['mean_7']=g.transform(lambda x:x.shift(1).rolling(7,min_periods=1).mean())
    return df
def train(frame):
    df=make_features(frame).dropna(subset=['lag_1','lag_7']).copy()
    if len(df)<30: raise ValueError('At least 30 valid historical records are required to train the model.')
    cut=max(1,int(len(df)*.8)); train_df,test_df=df.iloc[:cut],df.iloc[cut:]
    cat=['weather','category']; num=[x for x in FEATURES if x not in cat]
    prep=ColumnTransformer([('num',Pipeline([('impute',SimpleImputer(strategy='median'))]),num),('cat',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('onehot',OneHotEncoder(handle_unknown='ignore'))]),cat)])
    candidates={'Linear Regression':LinearRegression(),'Random Forest':RandomForestRegressor(n_estimators=180,min_samples_leaf=2,random_state=42),'Gradient Boosting':GradientBoostingRegressor(random_state=42)}; results=[]; best=None
    for name,reg in candidates.items():
        pipe=Pipeline([('prep',prep),('model',reg)]); pipe.fit(train_df[FEATURES],train_df.quantity_sold); y=pipe.predict(test_df[FEATURES]); metric={'model_name':name,'mae':float(mean_absolute_error(test_df.quantity_sold,y)),'rmse':float(mean_squared_error(test_df.quantity_sold,y)**.5),'r2':float(r2_score(test_df.quantity_sold,y))}; results.append(metric)
        if best is None or metric['mae']<best[0]['mae']: best=(metric,pipe)
    MODEL.parent.mkdir(exist_ok=True); joblib.dump({'pipeline':best[1],'model_name':best[0]['model_name'],'features':FEATURES},MODEL); return results,best[0]
def predict(history, context):
    if not MODEL.exists(): raise ValueError('No trained model found. Train the model first.')
    saved=joblib.load(MODEL); history=history.copy(); history['date']=pd.to_datetime(history['date']); target=pd.Timestamp(context['prediction_date']); item=history[history.food_item_id==context['food_item_id']].sort_values('date')
    if len(item)<7: baseline=max(0,item.quantity_sold.mean() if len(item) else 0); return round(baseline),'Historical average fallback (insufficient item history)'
    prior=item[item.date<target].tail(7); latest=prior.iloc[-1]; row={'day':target.day,'month':target.month,'dow':target.dayofweek,'weekend':int(target.dayofweek>=5),'lag_1':prior.quantity_sold.iloc[-1],'lag_7':prior.quantity_sold.iloc[0],'mean_3':prior.quantity_sold.tail(3).mean(),'mean_7':prior.quantity_sold.mean(),'holiday':int(context['holiday']),'exam_day':int(context['exam_day']),'special_event':int(context['special_event']),'weather':context['weather'],'temperature':context['temperature'],'category':latest.category,'price':latest.price}
    return max(0,round(float(saved['pipeline'].predict(pd.DataFrame([row]))[0]))),saved['model_name']
