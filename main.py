from fastapi import FastAPI, HTTPException, Depends
from sample import orders, tokens
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

app = FastAPI()
security = HTTPBearer()

def get_current_customer(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    token_customer = tokens.get(token)
    if token_customer is None:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return token_customer

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/orders/{order_id}")
def get_order(order_id: str, customer: str = Depends(get_current_customer)):

    order = next((o for o in orders if o["order_id"] == order_id), None)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    elif order["customer_id"] != customer:
        raise HTTPException(status_code=403, detail="Forbidden")    
    return order

@app.get("/orders")
def get_orders(customer: str = Depends(get_current_customer)):
    return [o for o in orders if o["customer_id"] == customer]