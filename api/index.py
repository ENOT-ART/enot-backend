# --- Подключаем необходимые инструменты ---
from flask import Flask, request, jsonify
from flask_cors import CORS
from yookassa import Configuration, Payment, Webhook
import smtplib
import os
import json

# --- Создаем наше приложение ---
app = Flask(__name__)
CORS(app) 

# =======================================================================
# ЭТОТ БЛОК СОЗДАЕТ ССЫЛКУ НА ОПЛАТУ (как и раньше)
# =======================================================================
@app.route('/api/create-payment', methods=['POST'])
def create_payment_endpoint():
    try:
        Configuration.account_id = os.environ.get('YOOKASSA_SHOP_ID')
        Configuration.secret_key = os.environ.get('YOOKASSA_SECRET_KEY')
    except Exception as e:
        print(f"Ошибка чтения ключей ЮKassa: {e}")
        return jsonify({"error": "Ошибка конфигурации сервера"}), 500

    order_data = request.json
    print(f"Получены данные для создания платежа: {order_data}")

    try:
        payment = Payment.create({
            "amount": { "value": "690.00", "currency": "RUB" },
            "confirmation": {
                "type": "redirect",
                "return_url": "[https://enot-art.ru/success](https://enot-art.ru/success)" 
            },
            "capture": True,
            "description": f"Раскраска «{order_data['theme']}» для {order_data['childName']}",
            # ВАЖНО: Мы "прячем" все данные о заказе внутрь платежа.
            # ЮKassa вернет их нам, когда сообщит об успешной оплате.
            "metadata": order_data,
            "receipt": {
                "customer": { "email": order_data['email'] },
                "items": [{
                    "description": f"Комплект раскрасок «{order_data['theme']}»",
                    "quantity": "1.00",
                    "amount": { "value": "690.00", "currency": "RUB" },
                    "vat_code": "1",
                    "payment_mode": "full_prepayment",
                    "payment_subject": "intellectual_activity"
                }]
            }
        })
        return jsonify({"confirmationUrl": payment.confirmation.confirmation_url})
    except Exception as e:
        print(f"Ошибка создания платежа в ЮKassa: {e}")
        return jsonify({"error": "Не удалось создать платеж"}), 500

# =======================================================================
# !!! НОВЫЙ БЛОК: СЮДА "ЗВОНИТ" ЮKASSA ПОСЛЕ УСПЕШНОЙ ОПЛАТЫ !!!
# =======================================================================
@app.route('/api/webhook', methods=['POST'])
def yookassa_webhook():
    try:
        # Получаем уведомление от ЮKassa
        notification_object = json.loads(request.data)
        
        # Проверяем, что это уведомление об успешной оплате
        if notification_object['event'] == 'payment.succeeded':
            payment_info = notification_object['object']
            
            # Извлекаем "спрятанные" данные о заказе из metadata
            order_data = payment_info.get('metadata', {})
            
            print(f"Получено уведомление об успешной оплате! Данные заказа: {order_data}")

            # --- Отправляем письмо ВАМ ---
            try:
                EMAIL_ADDRESS = os.environ.get('EMAIL_ADDRESS')
                EMAIL_PASSWORD = os.environ.get('EMAIL_PASSWORD')
                
                subject = "УСПЕШНАЯ ОПЛАТА: Новый заказ на раскраску!"
                body = f"""
                Поздравляем! Только что был успешно оплачен заказ.

                Выбранная раскраска: {order_data.get('theme', 'Не указано')}
                Имя ребенка: {order_data.get('childName', 'Не указано')}
                E-mail клиента: {order_data.get('email', 'Не указано')}
                Yandex ClientID: {order_data.get('yandexClientID', 'Не указано')}
                """
                msg = f"Subject: {subject}\n\n{body}"

                with smtplib.SMTP_SSL('smtp.yandex.ru', 465) as server:
                    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
                    server.sendmail(EMAIL_ADDRESS, 'timchenko-mv@yandex.ru', msg.encode('UTF-8'))
                print("Уведомление об успешной оплате отправлено.")
            except Exception as e:
                print(f"Критическая ошибка отправки письма после оплаты: {e}")
        
        # Сообщаем ЮKassa, что мы все получили. Это обязательно!
        return jsonify({}), 200

    except Exception as e:
        print(f"Ошибка в обработчике webhook: {e}")
        return jsonify({}), 400
