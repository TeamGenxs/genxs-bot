import json
import os
import threading
import time
import base64
import requests
from io import BytesIO
from flask import Flask, request, jsonify
from flask_cors import CORS

TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN', '8904449081:AAGnserJhPKdfBZV0lDfn7JVAB3TskO6Vao')
TU_ID_TELEGRAM = int(os.environ.get('TU_ID_TELEGRAM', '8226700584'))

DB_FILE = "pagos.json"
if not os.path.exists(DB_FILE):
    with open(DB_FILE, 'w') as f:
        json.dump({"pagos": []}, f)

def leer_db():
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def guardar_db(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=2)

app = Flask(__name__)
CORS(app)

ultimo_update_id = 0

def enviar_foto_telegram(chat_id, imagen_base64, caption=""):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    try:
        if ',' in imagen_base64:
            imagen_base64 = imagen_base64.split(',')[1]
        img_bytes = base64.b64decode(imagen_base64)
        files = {'photo': ('comprobante.jpg', BytesIO(img_bytes), 'image/jpeg')}
        data = {'chat_id': chat_id, 'caption': caption, 'parse_mode': 'HTML'}
        r = requests.post(url, data=data, files=files, timeout=30)
        return r.json()
    except:
        return None

def enviar_mensaje(chat_id, texto, botones=None):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {"chat_id": chat_id, "text": texto, "parse_mode": "HTML"}
    if botones:
        data["reply_markup"] = json.dumps(botones)
    try:
        requests.post(url, json=data, timeout=10)
    except:
        pass

def verificar_respuestas():
    global ultimo_update_id
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates"
    params = {"offset": ultimo_update_id + 1, "timeout": 5}
    try:
        r = requests.get(url, params=params, timeout=10)
        updates = r.json().get("result", [])
        for update in updates:
            ultimo_update_id = update["update_id"]
            if "callback_query" in update:
                callback = update["callback_query"]
                data = callback["data"]
                msg = callback["message"]
                if data.startswith("aprobar_"):
                    pago_id = data.replace("aprobar_", "")
                    db = leer_db()
                    for pago in db["pagos"]:
                        if pago["id"] == pago_id:
                            pago["estado"] = "aprobado"
                            guardar_db(db)
                            break
                elif data.startswith("rechazar_"):
                    pago_id = data.replace("rechazar_", "")
                    db = leer_db()
                    for pago in db["pagos"]:
                        if pago["id"] == pago_id:
                            pago["estado"] = "rechazado"
                            guardar_db(db)
                            break
                try:
                    requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/editMessageReplyMarkup", json={"chat_id": msg["chat"]["id"], "message_id": msg["message_id"]}, timeout=10)
                except:
                    pass
    except:
        pass

@app.route('/')
def home():
    return "GENXS Bot Running!"

@app.route('/api/pago', methods=['POST'])
def recibir_pago():
    try:
        data = request.json
        pago_id = data.get("id")
        producto = data.get("producto")
        imagen = data.get("imagen")
        fecha = data.get("fecha")
        
        db = leer_db()
        db["pagos"].append({"id": pago_id, "producto": producto, "fecha": fecha, "estado": "pendiente", "facebook": None})
        guardar_db(db)
        
        caption = f"📥 <b>NUEVO PAGO</b>\n\n<b>ID:</b> <code>{pago_id}</code>\n<b>Producto:</b> {producto}\n<b>Fecha:</b> {fecha}"
        
        if imagen:
            enviar_foto_telegram(TU_ID_TELEGRAM, imagen, caption)
        
        botones = {"inline_keyboard": [[{"text": "✅ APROBAR", "callback_data": f"aprobar_{pago_id}"}, {"text": "❌ RECHAZAR", "callback_data": f"rechazar_{pago_id}"}]]}
        enviar_mensaje(TU_ID_TELEGRAM, "⬆️ Responde con los botones", botones)
        
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/pago/<pago_id>', methods=['GET'])
def verificar_pago(pago_id):
    db = leer_db()
    for pago in db["pagos"]:
        if pago["id"] == pago_id:
            return jsonify(pago)
    return jsonify({"estado": "pendiente"})

@app.route('/api/pago/<pago_id>/facebook', methods=['POST'])
def guardar_facebook(pago_id):
    data = request.json
    fb = data.get("facebook")
    db = leer_db()
    for pago in db["pagos"]:
        if pago["id"] == pago_id:
            pago["facebook"] = fb
            pago["estado"] = "completado"
            guardar_db(db)
            return jsonify({"ok": True})
    return jsonify({"error": "No encontrado"}), 404

if __name__ == '__main__':
    print("🤖 Bot GENXS iniciado")
    threading.Thread(target=verificar_respuestas, daemon=True).start()
    app.run(host='0.0.0.0', port=10000, debug=False)