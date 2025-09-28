import json
import os
import math
from fastapi import FastAPI, HTTPException, Form, Request, requests
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from flask import request
from passlib.context import CryptContext
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta

from htmlbackend import load_users

app = FastAPI()

class User(BaseModel):
    id: str
    username: str
    password: str
    role: str
    coin: int
    premium_expires: Optional[str] = None

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="admin_pages")

# Hàm lấy các số liệu từ file JSON
def get_totalrevenue_from_json():
    # Mở file orders.json và đọc dữ liệu
    with open('database/orders.json', 'r', encoding='utf-8') as file:
        orders = json.load(file)
    # Tính tổng doanh thu (ưu tiên key 'amount', fallback 'total_price')
    total_revenue = 0
    if isinstance(orders, dict):
        order_list = orders.values()
    else:
        order_list = orders
    for order in order_list:
        val = order.get('amount') or order.get('total_price')
        # lọc ra trạng thái là paid
        if order.get('status') == 'paid':
            try:
                total_revenue += int(val)
            except (TypeError, ValueError):
                continue
    return total_revenue

# Đếm số lượng đơn hàng từ file JSON
def count_orders_from_json():
    with open('database/orders.json', 'r', encoding='utf-8') as file:
        orders = json.load(file)
    if isinstance(orders, dict):
        return len(orders)
    elif isinstance(orders, list):
        return len(orders)
    return 0

def count_users():
    users = load_users()
    # chỉ đếm vai trò là user
    return len([user for user in users if user['role'] == 'user'])

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    total_revenue = get_totalrevenue_from_json()
    total_orders = count_orders_from_json()
    total_users = count_users()
    return templates.TemplateResponse("admin_page.html", {"request": request, "total_revenue": total_revenue, "total_orders": total_orders, "total_users": total_users})

@app.get("/users", response_class=HTMLResponse)
async def get_users(request: Request):
    with open('database/users.json', 'r', encoding='utf-8') as file:
        users = json.load(file)
    if isinstance(users, dict):
        user_list = list(users.values())
    else:
        user_list = users
    return templates.TemplateResponse("users.html", {"request": request, "users": user_list})

def load_users():
    with open('database/users.json', 'r', encoding='utf-8') as file:
        users = json.load(file)
    if isinstance(users, dict):
        return list(users.values())
    return users

def save_users(users):
    with open('database/users.json', 'w', encoding='utf-8') as file:
        json.dump(users, file, indent=4, ensure_ascii=False)

@app.post("/update_user", response_class=JSONResponse)
async def update_user(
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    coin: str = Form(...),
    premium_expires: str = Form(...),
):
    users = load_users()
    user_found = False
    for user in users:
        if user['username'] == username:
            user['username'] = username
            user['password'] = password
            user['role'] = role
            try:
                user['coin'] = int(coin)
            except ValueError:
                user['coin'] = coin
            user['premium_expires'] = premium_expires if premium_expires else None
            user_found = True
            break
    if not user_found:
        return JSONResponse(status_code=404, content={"message": "User not found"})
    save_users(users)
    return RedirectResponse(url="/users", status_code=303)

@app.post("/delete_user/{username}", response_class=JSONResponse)
async def delete_user(username: str):
    users = load_users()
    users = [user for user in users if user['username'] != username]
    save_users(users)
    return RedirectResponse(url="/users", status_code=303)

