from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
import paho.mqtt.client as mqtt
import json
import sqlite3
from datetime import datetime, timedelta
import threading
import pytz

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'  # Thay bằng khóa bí mật của bạn
socketio = SocketIO(app, async_mode='threading')

# Cấu hình MQTT
MQTT_BROKER = "192.168.130.214"
MQTT_PORT = 1883
MQTT_USER = "letoan"
MQTT_PASS = "12345"
MQTT_TOPIC_SENSORS = "esp/sensors/data"
MQTT_TOPIC_STATUS = "esp/status"
MQTT_TOPIC_CONTROL = "esp/led_control"
MQTT_TOPIC_HEARTBEAT = "esp/heartbeat"

# Cơ sở dữ liệu
DB_FILE = "iot_data.db"

# Múi giờ
VN_TZ = pytz.timezone('Asia/Ho_Chi_Minh')
UTC_TZ = pytz.utc

# Trạng thái kết nối ESP
last_sensor_time = None
ESP_TIMEOUT = 3  # Giây
last_connection_status = None

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS sensor_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        temperature REAL,
        humidity REAL,
        light REAL
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS led_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        led TEXT,
        status TEXT
    )""")
    conn.commit()
    conn.close()

init_db()

# MQTT client với callback API mới nhất
mqtt_client = mqtt.Client(client_id="flask_server", callback_api_version=mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)

def on_connect(client, userdata, flags, reason_code, properties=None):
    print(f"Kết nối MQTT với mã: {reason_code}")
    client.subscribe(MQTT_TOPIC_SENSORS)
    client.subscribe(MQTT_TOPIC_STATUS)
    client.subscribe(MQTT_TOPIC_HEARTBEAT)

def on_message(client, userdata, msg):
    global last_sensor_time, last_connection_status
    topic = msg.topic
    payload = msg.payload.decode('utf-8')
    print(f"Nhận tin nhắn trên {topic}: {payload}")
    
    current_time = datetime.now(UTC_TZ)
    last_sensor_time = current_time
    
    if topic == MQTT_TOPIC_HEARTBEAT:
        old_status = last_connection_status
        if payload == "online":
            last_connection_status = True
            if old_status != last_connection_status:
                socketio.emit('connection_status', {'esp_connected': True, 'message': 'ESP8266 kết nối thành công'})
        elif payload == "offline":
            last_connection_status = False
            mqtt_client.publish(MQTT_TOPIC_CONTROL, "ALL_LED_OFF")
            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            current_time_str = current_time.strftime('%Y-%m-%d %H:%M:%S')
            for led in ['LED1', 'LED2', 'LED3']:
                cur.execute("INSERT INTO led_history (timestamp, led, status) VALUES (?, ?, ?)",
                            (current_time_str, led, "OFF"))
            conn.commit()
            conn.close()
            if old_status != last_connection_status:
                socketio.emit('connection_status', {'esp_connected': False, 'message': 'ESP8266 mất kết nối'})
    
    elif topic == MQTT_TOPIC_SENSORS:
        try:
            data = json.loads(payload)
            temp = data.get('temperature')
            hum = data.get('humidity')
            lux = data.get('light')
            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            cur.execute("INSERT INTO sensor_data (timestamp, temperature, humidity, light) VALUES (?, ?, ?, ?)",
                        (current_time.strftime('%Y-%m-%d %H:%M:%S'), temp, hum, lux))
            conn.commit()
            conn.close()
            socketio.emit('sensor_data', {'temperature': temp, 'humidity': hum, 'light': lux, 'timestamp': format_timestamp(current_time.strftime('%Y-%m-%d %H:%M:%S'))})
        except Exception as e:
            print(f"Lỗi xử lý dữ liệu cảm biến: {e}")
    
    elif topic == MQTT_TOPIC_STATUS:
        parts = payload.split()
        if len(parts) >= 4 and parts[0] == "LED" and parts[2] == "is":
            led_num = parts[1]
            status = parts[3]
            led = f"LED{led_num}"
            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            cur.execute("INSERT INTO led_history (timestamp, led, status) VALUES (?, ?, ?)",
                        (current_time.strftime('%Y-%m-%d %H:%M:%S'), led, status))
            conn.commit()
            conn.close()
            socketio.emit('led_status', {led: status == 'ON'})
        elif payload in ["All LEDs are ON", "All LEDs are OFF"]:
            status = "ON" if payload == "All LEDs are ON" else "OFF"
            for led in ['LED1', 'LED2', 'LED3']:
                conn = sqlite3.connect(DB_FILE)
                cur = conn.cursor()
                cur.execute("INSERT INTO led_history (timestamp, led, status) VALUES (?, ?, ?)",
                            (current_time.strftime('%Y-%m-%d %H:%M:%S'), led, status))
                conn.commit()
                conn.close()
            socketio.emit('led_status', {led: status == 'ON' for led in ['LED1', 'LED2', 'LED3']})
        elif payload in ["All external LEDs are ON", "All external LEDs are OFF"]:
            status = "ON" if payload == "All external LEDs are ON" else "OFF"
            for led in ['LED1', 'LED2', 'LED3']:
                conn = sqlite3.connect(DB_FILE)
                cur = conn.cursor()
                cur.execute("INSERT INTO led_history (timestamp, led, status) VALUES (?, ?, ?)",
                            (current_time.strftime('%Y-%m-%d %H:%M:%S'), led, status))
                conn.commit()
                conn.close()
            socketio.emit('led_status', {led: status == 'ON' for led in ['LED1', 'LED2', 'LED3']})

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

def start_mqtt():
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()

# Kiểm tra trạng thái kết nối
def check_connection_status():
    global last_sensor_time, last_connection_status
    while True:
        current_time = datetime.now(UTC_TZ)
        is_connected = last_sensor_time is not None and (current_time - last_sensor_time).total_seconds() < ESP_TIMEOUT
        if last_connection_status != is_connected and not is_connected:
            print("ESP8266 ngắt kết nối, tắt tất cả đèn")
            mqtt_client.publish(MQTT_TOPIC_CONTROL, "ALL_LED_OFF")
            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            current_time_str = current_time.strftime('%Y-%m-%d %H:%M:%S')
            for led in ['LED1', 'LED2', 'LED3']:
                cur.execute("INSERT INTO led_history (timestamp, led, status) VALUES (?, ?, ?)",
                            (current_time_str, led, "OFF"))
            conn.commit()
            conn.close()
            last_connection_status = False
            socketio.emit('connection_status', {'esp_connected': False, 'message': 'ESP8266 mất kết nối'})
        elif last_connection_status != is_connected and is_connected:
            last_connection_status = True
            socketio.emit('connection_status', {'esp_connected': True, 'message': 'ESP8266 kết nối thành công'})
        threading.Event().wait(1)

threading.Thread(target=start_mqtt, daemon=True).start()
threading.Thread(target=check_connection_status, daemon=True).start()

def format_timestamp(timestamp):
    if not timestamp:
        return ""
    try:
        utc_time = UTC_TZ.localize(datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S'))
        vn_time = utc_time.astimezone(VN_TZ)
        return vn_time.strftime('%d/%m/%Y %H:%M:%S')
    except Exception as e:
        print(f"Lỗi định dạng thời gian: {e}")
        return timestamp

@app.route('/')
def index():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    one_hour_ago = datetime.now(UTC_TZ) - timedelta(hours=1)
    cur.execute("SELECT timestamp, temperature, humidity, light FROM sensor_data WHERE timestamp > ? ORDER BY timestamp ASC",
                (one_hour_ago.strftime('%Y-%m-%d %H:%M:%S'),))
    data = cur.fetchall()
    
    cur.execute("SELECT temperature, humidity, light, timestamp FROM sensor_data ORDER BY timestamp DESC LIMIT 1")
    latest_sensor = cur.fetchone() or (0, 0, 0, datetime.now(UTC_TZ).strftime('%Y-%m-%d %H:%M:%S'))
    latest_sensor = {
        'temperature': latest_sensor[0],
        'humidity': latest_sensor[1],
        'light': latest_sensor[2],
        'timestamp': format_timestamp(latest_sensor[3])
    }
    
    cur.execute("""
        SELECT led, status 
        FROM led_history 
        WHERE (led, timestamp) IN (
            SELECT led, MAX(timestamp) 
            FROM led_history 
            WHERE led IN ('LED1', 'LED2', 'LED3') 
            GROUP BY led
        )
    """)
    led_states = {row[0]: row[1] == 'ON' for row in cur.fetchall()}
    
    conn.close()
    
    labels = [format_timestamp(row[0]) for row in data]
    temps = [row[1] for row in data]
    hums = [row[2] for row in data]
    lights = [row[3] for row in data]
    
    esp_connected = last_connection_status if last_connection_status is not None else (last_sensor_time is not None and (datetime.now(UTC_TZ) - last_sensor_time).total_seconds() < ESP_TIMEOUT)
    
    return render_template('index.html', 
                         labels=labels, 
                         temps=temps, 
                         hums=hums, 
                         lights=lights,
                         led_states=led_states,
                         latest_sensor=latest_sensor,
                         esp_connected=esp_connected)

@app.route('/data_sensor', methods=['GET'])
def data_sensor():
    sensor_type = request.args.get('sensor', '')
    value = request.args.get('value', '')
    date = request.args.get('date', '')
    try:
        page_limit = int(request.args.get('limit', 10))
        page = int(request.args.get('page', 1))
    except ValueError:
        page_limit = 10
        page = 1
    
    page_limit = max(10, min(page_limit, 100))
    page = max(1, page)
    offset = (page - 1) * page_limit
    
    conn = sqlite3.connect(DB_FILE)
    try:
        cur = conn.cursor()
        
        # Xử lý value (chuyển thành float cho tìm kiếm chính xác)
        value_float = None
        if value:
            try:
                value_float = float(value)
            except ValueError:
                return jsonify({'status': 'error', 'message': 'Giá trị phải là số'}), 400
        
        # Xử lý date
        utc_time_str = None
        op = None
        if date:
            time_formats = [
                '%d/%m/%Y %H:%M:%S',
                '%d/%m/%Y %H:%M',
                '%d/%m/%Y %H',
                '%d/%m/%Y'
            ]
            for fmt in time_formats:
                try:
                    vn_time = datetime.strptime(date, fmt)
                    vn_time = VN_TZ.localize(vn_time)
                    utc_time = vn_time.astimezone(UTC_TZ)
                    if fmt == '%d/%m/%Y %H:%M:%S':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H:%M:%S')
                        op = '='
                    elif fmt == '%d/%m/%Y %H:%M':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H:%M') + '%'
                        op = 'LIKE'
                    elif fmt == '%d/%m/%Y %H':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H') + '%'
                        op = 'LIKE'
                    elif fmt == '%d/%m/%Y':
                        utc_time_str = utc_time.strftime('%Y-%m-%d') + '%'
                        op = 'LIKE'
                    break
                except ValueError:
                    continue
            if not utc_time_str:
                return jsonify({'status': 'error', 'message': 'Định dạng ngày không hợp lệ'}), 400
        
        # Xây dựng conditions chung
        conditions = ""
        params_one = []
        if value_float is not None:
            conditions += " AND {field} = ?"
            params_one.append(value_float)
        if utc_time_str:
            conditions += f" AND timestamp {op} ?"
            params_one.append(utc_time_str)
        
        # Xây dựng query và count_query
        if sensor_type in ['temperature', 'humidity', 'light']:
            query = f"SELECT '{sensor_type}' AS sensor_type, {sensor_type} AS value, timestamp FROM sensor_data WHERE 1=1" + conditions.replace('{field}', sensor_type)
            params = params_one[:]
            count_query = f"SELECT COUNT(*) FROM sensor_data WHERE 1=1" + conditions.replace('{field}', sensor_type)
            count_params = params_one[:]
        else:
            fields = ['temperature', 'humidity', 'light']
            query_parts = []
            for field in fields:
                part_conditions = conditions.format(field=field)
                query_parts.append(f"SELECT '{field}' AS sensor_type, {field} AS value, timestamp FROM sensor_data WHERE 1=1 {part_conditions}")
            query = " UNION ALL ".join(query_parts)
            params = params_one * 3  # Lặp params cho 3 phần UNION
            
            count_parts = []
            for field in fields:
                part_conditions = conditions.format(field=field)
                count_parts.append(f"SELECT COUNT(*) AS cnt FROM sensor_data WHERE 1=1 {part_conditions}")
            count_query = "SELECT SUM(cnt) FROM (" + " UNION ALL ".join(count_parts) + ")"
            count_params = params_one * 3
        
        # Thêm phân trang vào query
        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([page_limit, offset])
        
        # Thực hiện truy vấn
        cur.execute(query, params)
        sensor_data = [
            {
                'sensor_type': row[0],
                'value': row[1],
                'timestamp': format_timestamp(row[2])
            } for row in cur.fetchall()
        ]
        
        # Tính tổng số bản ghi
        cur.execute(count_query, count_params)
        total = cur.fetchone()[0]
        total_pages = (total // page_limit) + 1 if total % page_limit else total // page_limit
        
        # Lấy dữ liệu cảm biến mới nhất
        cur.execute("SELECT temperature, humidity, light, timestamp FROM sensor_data ORDER BY timestamp DESC LIMIT 1")
        latest_sensor = cur.fetchone() or (0, 0, 0, datetime.now(UTC_TZ).strftime('%Y-%m-%d %H:%M:%S'))
        latest_sensor = {
            'temperature': latest_sensor[0],
            'humidity': latest_sensor[1],
            'light': latest_sensor[2],
            'timestamp': format_timestamp(latest_sensor[3])
        }
        
        # Trả về JSON cho yêu cầu AJAX
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            esp_connected = last_connection_status if last_connection_status is not None else (
                last_sensor_time is not None and (datetime.now(UTC_TZ) - last_sensor_time).total_seconds() < ESP_TIMEOUT
            )
            response = {
                'status': 'success',
                'sensor_data': sensor_data,
                'latest_sensor': latest_sensor,
                'esp_connected': esp_connected,
                'total_pages': total_pages,
                'current_page': page,
                'page_limit': page_limit
            }
            if not sensor_data:
                response['message'] = 'Không tìm thấy dữ liệu phù hợp'
            return jsonify(response)
    
    finally:
        conn.close()
    
    # Trả về HTML cho yêu cầu thông thường
    return render_template('data_sensor.html', 
                         sensor_data=sensor_data, 
                         latest_sensor=latest_sensor,
                         total_pages=total_pages, 
                         current_page=page,
                         sensor_type=sensor_type,
                         value=value,
                         date=date,
                         page_limit=page_limit)

@app.route('/history', methods=['GET'])
def history():
    light_filter = request.args.get('light', '')
    status_filter = request.args.get('status', '')
    time_filter = request.args.get('time', '')
    try:
        page_limit = int(request.args.get('limit', 10))
        page = int(request.args.get('page', 1))
    except ValueError:
        page_limit = 50
        page = 1
    
    page_limit = max(10, min(page_limit, 100))
    page = max(1, page)
    offset = (page - 1) * page_limit
    
    conn = sqlite3.connect(DB_FILE)
    try:
        cur = conn.cursor()
        
        # Xây dựng truy vấn SQL
        query = "SELECT timestamp, led, status FROM led_history WHERE 1=1"
        count_query = "SELECT COUNT(*) FROM led_history WHERE 1=1"
        params = []
        count_params = []
        
        # Xử lý bộ lọc light
        if light_filter:
            query += " AND led = ?"
            count_query += " AND led = ?"
            params.append(light_filter)
            count_params.append(light_filter)
        
        # Xử lý bộ lọc status
        if status_filter:
            query += " AND status = ?"
            count_query += " AND status = ?"
            params.append(status_filter)
            count_params.append(status_filter)
        
        # Xử lý bộ lọc time
        utc_time_str = None
        op = None
        if time_filter:
            time_formats = [
                '%d/%m/%Y %H:%M:%S',
                '%d/%m/%Y %H:%M',
                '%d/%m/%Y %H',
                '%d/%m/%Y'
            ]
            for fmt in time_formats:
                try:
                    vn_time = datetime.strptime(time_filter, fmt)
                    vn_time = VN_TZ.localize(vn_time)
                    utc_time = vn_time.astimezone(UTC_TZ)
                    if fmt == '%d/%m/%Y %H:%M:%S':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H:%M:%S')
                        op = '='
                    elif fmt == '%d/%m/%Y %H:%M':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H:%M') + '%'
                        op = 'LIKE'
                    elif fmt == '%d/%m/%Y %H':
                        utc_time_str = utc_time.strftime('%Y-%m-%d %H') + '%'
                        op = 'LIKE'
                    elif fmt == '%d/%m/%Y':
                        utc_time_str = utc_time.strftime('%Y-%m-%d') + '%'
                        op = 'LIKE'
                    break
                except ValueError:
                    continue
            if not utc_time_str:
                return jsonify({'status': 'error', 'message': 'Định dạng thời gian không hợp lệ'}), 400
            query += f" AND timestamp {op} ?"
            count_query += f" AND timestamp {op} ?"
            params.append(utc_time_str)
            count_params.append(utc_time_str)
        
        # Thêm phân trang
        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([page_limit, offset])
        
        # Thực hiện truy vấn
        cur.execute(query, params)
        history_data = [
            {
                'timestamp': format_timestamp(row[0]),
                'led': row[1],
                'status': row[2]
            } for row in cur.fetchall()
        ]
        
        # Tính tổng số bản ghi
        cur.execute(count_query, count_params)
        total = cur.fetchone()[0]
        total_pages = (total // page_limit) + 1 if total % page_limit else total // page_limit
        
        # Trả về JSON cho yêu cầu AJAX
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            response = {
                'status': 'success',
                'history_data': history_data,
                'total_pages': total_pages,
                'current_page': page,
                'page_limit': page_limit
            }
            if not history_data:
                response['message'] = 'Không tìm thấy dữ liệu lịch sử phù hợp'
            return jsonify(response)
    
    finally:
        conn.close()
    
    # Trả về HTML cho yêu cầu thông thường
    return render_template('history.html', 
                         history_data=history_data, 
                         total_pages=total_pages, 
                         current_page=page,
                         light_filter=light_filter,
                         status_filter=status_filter,
                         time_filter=time_filter,
                         page_limit=page_limit)

@app.route('/toggle_led', methods=['POST'])
def toggle_led():
    global last_connection_status
    if last_connection_status is None or not last_connection_status:
        return jsonify({'status': 'error', 'message': 'ESP8266 không kết nối'}), 503
    
    data = request.get_json()
    led = data.get('led')
    state = data.get('state')
    message = f"{led.upper()}_{'ON' if state else 'OFF'}"
    mqtt_client.publish(MQTT_TOPIC_CONTROL, message)
    print(f"Đã gửi lệnh: {message}")
    return jsonify({'status': 'success'})

@app.route('/toggle_all_leds', methods=['POST'])
def toggle_all_leds():
    global last_connection_status
    if last_connection_status is None or not last_connection_status:
        return jsonify({'status': 'error', 'message': 'ESP8266 không kết nối'}), 503
    
    data = request.get_json()
    state = data.get('state')
    message = f"ALL_LED_{'ON' if state else 'OFF'}"
    mqtt_client.publish(MQTT_TOPIC_CONTROL, message)
    print(f"Đã gửi lệnh: {message}")
    return jsonify({'status': 'success'})

if __name__ == '__main__':
    socketio.run(app, debug=False, host='0.0.0.0')