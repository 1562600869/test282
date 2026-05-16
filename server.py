#!/usr/bin/env python3
import copy
import json
import math
import os
import threading
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

DATA_LOCK = threading.Lock()
DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "users": {},
        "bikes": {},
        "rides": [],
        "parking_spots": [],
        "next_user_id": 1,
        "next_bike_id": 1000
    }

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def haversine_distance(lat1, lng1, lat2, lng2):
    r = 6371000
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    lng1_rad = math.radians(lng1)
    lng2_rad = math.radians(lng2)
    delta_lat = lat2_rad - lat1_rad
    delta_lng = lng2_rad - lng1_rad
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    d = 2 * r * math.asin(math.sqrt(a))
    return d

def calculate_distance(lat1, lng1, lat2, lng2):
    return haversine_distance(lat1, lng1, lat2, lng2)

class BikeShareHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory='.', **kwargs)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def parse_json_body(self):
        content_length = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(content_length).decode('utf-8'))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/' or path == '':
            self.path = '/index.html'
            return super().do_GET()
        elif path.startswith(('/index.html', '/style.css', '/app.js')):
            return super().do_GET()
        elif path == '/api/bikes':
            with DATA_LOCK:
                data = load_data()
                return self.send_json({"bikes": data["bikes"]})
        elif path == '/api/parking-spots':
            with DATA_LOCK:
                data = load_data()
                return self.send_json({"parking_spots": data["parking_spots"]})
        elif path == '/api/stats':
            with DATA_LOCK:
                data = load_data()
                today = datetime.now().strftime('%Y-%m-%d')
                active_bikes = sum(1 for b in data["bikes"].values() if b["status"] in ["available", "riding"])
                today_rides = sum(1 for r in data["rides"] if r.get("date") == today and r.get("end_time"))
                revenue = sum(r.get("cost", 0) for r in data["rides"] if r.get("date") == today)
                broken_bikes = sum(1 for b in data["bikes"].values() if b["status"] == "maintenance")
                return self.send_json({
                    "active_bikes": active_bikes,
                    "today_rides": today_rides,
                    "revenue": revenue,
                    "broken_bikes": broken_bikes
                })
        elif path.startswith('/api/user/rides/'):
            username = path.split('/')[-1]
            with DATA_LOCK:
                data = load_data()
                user_rides = [r for r in data["rides"] if r["username"] == username]
                return self.send_json({"rides": sorted(user_rides, key=lambda x: x["start_time"], reverse=True)})
        elif path.startswith('/api/user/'):
            username = path.split('/')[-1]
            with DATA_LOCK:
                data = load_data()
                if username in data["users"]:
                    return self.send_json(data["users"][username])
                return self.send_json({"error": "用户不存在"}, 404)
        else:
            return self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/api/register':
            body = self.parse_json_body()
            username = body.get('username')
            password = body.get('password')
            with DATA_LOCK:
                data = load_data()
                if username in data["users"]:
                    return self.send_json({"error": "用户名已存在"}, 400)
                data["users"][username] = {
                    "username": username,
                    "password": password,
                    "balance": 0,
                    "deposit_paid": False,
                    "current_ride": None
                }
                save_data(data)
                return self.send_json({"success": True, "user": data["users"][username]})
        
        elif path == '/api/login':
            body = self.parse_json_body()
            username = body.get('username')
            password = body.get('password')
            with DATA_LOCK:
                data = load_data()
                if username not in data["users"] or data["users"][username]["password"] != password:
                    return self.send_json({"error": "用户名或密码错误"}, 400)
                return self.send_json({"success": True, "user": data["users"][username]})
        
        elif path == '/api/recharge':
            body = self.parse_json_body()
            username = body.get('username')
            amount = body.get('amount', 0)
            with DATA_LOCK:
                data = load_data()
                if username in data["users"]:
                    data["users"][username]["balance"] += amount
                    save_data(data)
                    return self.send_json({"success": True, "balance": data["users"][username]["balance"]})
                return self.send_json({"error": "用户不存在"}, 404)
        
        elif path == '/api/pay-deposit':
            body = self.parse_json_body()
            username = body.get('username')
            with DATA_LOCK:
                data = load_data()
                if username in data["users"]:
                    if data["users"][username]["balance"] >= 9900:
                        data["users"][username]["balance"] -= 9900
                        data["users"][username]["deposit_paid"] = True
                        save_data(data)
                        return self.send_json({"success": True, "balance": data["users"][username]["balance"]})
                    return self.send_json({"error": "余额不足，需99元"}, 400)
                return self.send_json({"error": "用户不存在"}, 404)
        
        elif path == '/api/bikes':
            body = self.parse_json_body()
            with DATA_LOCK:
                data = load_data()
                bike_id = str(data["next_bike_id"])
                data["next_bike_id"] += 1
                data["bikes"][bike_id] = {
                    "id": bike_id,
                    "model": body.get("model", "标准款"),
                    "status": body.get("status", "available"),
                    "lat": float(body.get("lat", 39.9042)),
                    "lng": float(body.get("lng", 116.4074))
                }
                save_data(data)
                return self.send_json({"success": True, "bike": data["bikes"][bike_id]})
        
        elif path == '/api/start-ride':
            body = self.parse_json_body()
            username = body.get('username')
            bike_id = str(body.get('bike_id'))
            with DATA_LOCK:
                data = load_data()
                if username not in data["users"]:
                    return self.send_json({"error": "用户不存在"}, 404)
                if bike_id not in data["bikes"]:
                    return self.send_json({"error": "车辆不存在"}, 404)
                if data["bikes"][bike_id]["status"] != "available":
                    return self.send_json({"error": "车辆不可用"}, 400)
                if not data["users"][username]["deposit_paid"]:
                    return self.send_json({"error": "请先支付押金"}, 400)
                if data["users"][username]["current_ride"]:
                    return self.send_json({"error": "您有正在进行的骑行"}, 400)
                
                ride_id = len(data["rides"]) + 1
                now = datetime.now().isoformat()
                today = datetime.now().strftime('%Y-%m-%d')
                ride = {
                    "id": ride_id,
                    "username": username,
                    "bike_id": bike_id,
                    "start_time": now,
                    "date": today,
                    "start_lat": data["bikes"][bike_id]["lat"],
                    "start_lng": data["bikes"][bike_id]["lng"],
                    "end_time": None,
                    "end_lat": None,
                    "end_lng": None,
                    "duration": 0,
                    "cost": 0
                }
                data["rides"].append(ride)
                data["bikes"][bike_id]["status"] = "riding"
                data["users"][username]["current_ride"] = ride_id
                save_data(data)
                return self.send_json({"success": True, "ride": ride})
        
        elif path == '/api/end-ride':
            body = self.parse_json_body()
            username = body.get('username')
            end_lat = float(body.get('lat'))
            end_lng = float(body.get('lng'))
            with DATA_LOCK:
                data = load_data()
                if username not in data["users"]:
                    return self.send_json({"error": "用户不存在"}, 404)
                ride_id = data["users"][username]["current_ride"]
                if not ride_id:
                    return self.send_json({"error": "没有正在进行的骑行"}, 400)
                
                ride = next((r for r in data["rides"] if r["id"] == ride_id), None)
                if not ride:
                    return self.send_json({"error": "骑行记录不存在"}, 404)
                
                bike_id = ride["bike_id"]
                start = datetime.fromisoformat(ride["start_time"])
                end = datetime.now()
                duration = int((end - start).total_seconds() / 60)
                if duration < 1:
                    duration = 0
                
                free_minutes = 15
                chargeable = max(0, duration - free_minutes)
                cost = chargeable * 1
                
                in_parking = False
                for spot in data["parking_spots"]:
                    dist = haversine_distance(end_lat, end_lng, spot["lat"], spot["lng"])
                    if dist <= spot["radius"]:
                        in_parking = True
                        break
                if not in_parking:
                    cost += 100
                
                if data["users"][username]["balance"] < cost:
                    return self.send_json({"error": f"余额不足，需{cost/100:.2f}元"}, 400)
                
                data_backup = copy.deepcopy(data)
                try:
                    ride["end_time"] = end.isoformat()
                    ride["end_lat"] = end_lat
                    ride["end_lng"] = end_lng
                    ride["duration"] = duration
                    ride["cost"] = cost
                    
                    data["users"][username]["balance"] -= cost
                    data["users"][username]["current_ride"] = None
                    data["bikes"][bike_id]["lat"] = end_lat
                    data["bikes"][bike_id]["lng"] = end_lng
                    data["bikes"][bike_id]["status"] = "available"
                    
                    save_data(data)
                except Exception as e:
                    data = data_backup
                    save_data(data)
                    return self.send_json({"error": "事务执行失败，已回滚"}, 500)
                
                return self.send_json({
                    "success": True, 
                    "duration": duration, 
                    "cost": cost, 
                    "in_parking": in_parking,
                    "balance": data["users"][username]["balance"]
                })
        
        elif path == '/api/parking-spots':
            body = self.parse_json_body()
            with DATA_LOCK:
                data = load_data()
                spot = {
                    "id": len(data["parking_spots"]) + 1,
                    "name": body.get("name", ""),
                    "lat": float(body.get("lat")),
                    "lng": float(body.get("lng")),
                    "radius": float(body.get("radius", 50))
                }
                data["parking_spots"].append(spot)
                save_data(data)
                return self.send_json({"success": True, "spot": spot})
        
        else:
            return self.send_json({"error": "Not found"}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/bikes/'):
            bike_id = path.split('/')[-1]
            body = self.parse_json_body()
            with DATA_LOCK:
                data = load_data()
                if bike_id in data["bikes"]:
                    if "status" in body:
                        data["bikes"][bike_id]["status"] = body["status"]
                    if "lat" in body and "lng" in body:
                        data["bikes"][bike_id]["lat"] = float(body["lat"])
                        data["bikes"][bike_id]["lng"] = float(body["lng"])
                    save_data(data)
                    return self.send_json({"success": True, "bike": data["bikes"][bike_id]})
                return self.send_json({"error": "车辆不存在"}, 404)
        
        return self.send_json({"error": "Not found"}, 404)

def run(server_class=HTTPServer, handler_class=BikeShareHandler, port=9090):
    server_address = ('127.0.0.1', port)
    httpd = server_class(server_address, handler_class)
    print(f"共享单车管理系统启动在 http://127.0.0.1:{port}")
    httpd.serve_forever()

if __name__ == '__main__':
    with DATA_LOCK:
        d = load_data()
        if not d["parking_spots"]:
            d["parking_spots"] = [
                {"id": 1, "name": "北京站", "lat": 39.9042, "lng": 116.4274, "radius": 50},
                {"id": 2, "name": "天安门", "lat": 39.9042, "lng": 116.4074, "radius": 50},
                {"id": 3, "name": "王府井", "lat": 39.9139, "lng": 116.4103, "radius": 50}
            ]
        if not d["bikes"]:
            for i in range(5):
                d["bikes"][str(d["next_bike_id"])] = {
                    "id": str(d["next_bike_id"]),
                    "model": "标准款",
                    "status": "available",
                    "lat": 39.9042 + (i-2)*0.01,
                    "lng": 116.4074 + (i-2)*0.01
                }
                d["next_bike_id"] += 1
        save_data(d)
    run()
