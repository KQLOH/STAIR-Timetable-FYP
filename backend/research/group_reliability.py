"""Small ridge-logistic reliability model; group cross-fitting belongs to runner.

This is an experimental ranking/calibration model, never calendar authority or
a replacement for mandatory source/constraint/owner approval requirements.
"""
import numpy as np

class RidgeReliability:
    def __init__(self,penalty=1.0):self.penalty=penalty
    def fit(self,x,y):
        x=np.asarray(x,float);y=np.asarray(y,float)
        if x.ndim!=2 or len(x)!=len(y) or not len(x) or not np.isfinite(x).all():raise ValueError('INVALID_RELIABILITY_TRAINING')
        self.mean=x.mean(0);self.scale=x.std(0);self.scale[self.scale<1e-8]=1
        z=np.column_stack([np.ones(len(x)),(x-self.mean)/self.scale]);self.coef=np.zeros(z.shape[1])
        self.coef[0]=np.log((y.sum()+.5)/(len(y)-y.sum()+.5))
        ridge=np.eye(z.shape[1])*self.penalty;ridge[0,0]=1e-6
        for _ in range(40):
            p=1/(1+np.exp(-np.clip(z@self.coef,-30,30)))
            gradient=z.T@(p-y)+ridge@self.coef
            hessian=(z.T*(p*(1-p)))@z+ridge
            delta=np.linalg.solve(hessian,gradient);self.coef-=delta
            if np.max(np.abs(delta))<1e-7:break
        return self
    def predict(self,x):
        x=np.asarray(x,float)
        if not np.isfinite(x).all():raise ValueError('NONFINITE_RELIABILITY_FEATURE')
        z=np.column_stack([np.ones(len(x)),(x-self.mean)/self.scale])
        return 1/(1+np.exp(-np.clip(z@self.coef,-30,30)))
    def record(self):return {'mean':self.mean.tolist(),'scale':self.scale.tolist(),'coefficients':self.coef.tolist(),'ridge':self.penalty}
