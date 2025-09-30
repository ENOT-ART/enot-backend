# --- Подключаем необходимые инструменты ---
from flask import Flask, request, jsonify
from flask_cors import CORS # Инструмент, чтобы разрешить сайту общаться с сервером
from yookassa import Configuration, Payment
import smtplib
import os # Инструмент для безопасного чтения секретных ключей

# --- Создаем наше приложение ---
app = Flask(__name__)
# Разрешаем нашему сайту (лендингу) обращаться к этой программе
CORS(app) 

# --- Главный и единственный "обработчик" ---
# Он будет ждать запросы от вашего сайта по адресу /api/create-payment
@app.route('/api/create-payment', methods=['POST'])
def create_payment_endpoint():
    # 1. Безопасно получаем секретные ключи
    try:
        Configuration.account_id = os.environ.get('YOOKASSA_SHOP_ID')
        Configuration.secret_key = os.environ.get('YOOKASSA_SECRET_KEY')
        EMAIL_ADDRESS = os.environ.get('EMAIL_ADDRESS')
        EMAIL_PASSWORD = os.environ.get('EMAIL_PASSWORD')
    except Exception as e:
        print(f"Ошибка чтения секретных ключей: {e}")
        return jsonify({"error": "Ошибка конфигурации сервера"}), 500

    # 2. Получаем данные о заказе, которые прислал сайт
    order_data = request.json
    print(f"Получены данные: {order_data}")
    
    # 3. Создаем платеж в ЮKassa
    try:
        payment = Payment.create({
            "amount": { "value": "690.00", "currency": "RUB" },
            "confirmation": {
                "type": "redirect",
                "return_url": "https://enot-art.ru/success" 
            },
            "capture": True,
            "description": f"Раскраска «{order_data['theme']}» для {order_data['childName']}",
            # --- ДОБАВЛЕН БЛОК ДЛЯ ЧЕКА (54-ФЗ) ---
            "receipt": {
                "customer": {
                    "email": order_data['email']
                },
                "items": [
                    {
                        "description": f"Комплект раскрасок «{order_data['theme']}»",
                        "quantity": "1.00",
                        "amount": {
                            "value": "690.00",
                            "currency": "RUB"
                        },
                        "vat_code": "1", # 1 = Без НДС
                        "payment_mode": "full_prepayment",
                        "payment_subject": "intellectual_activity"
                    }
                ]
            }
            # --- КОНЕЦ БЛОКА ДЛЯ ЧЕКА ---
        })
        confirmation_url = payment.confirmation.confirmation_url
    except Exception as e:
        print(f"Ошибка создания платежа в ЮKassa: {e}")
        return jsonify({"error": "Не удалось создать платеж"}), 500

    # 4. Отправляем письмо ВАМ с деталями заказа
    try:
        subject = "Новый заказ на раскраску!"
        body = f"""
        Выбранная раскраска: {order_data['theme']}
        Имя ребенка: {order_data['childName']}
        E-mail клиента: {order_data['email']}
        Yandex ClientID: {order_data['yandexClientID']}
        """
        msg = f"Subject: {subject}\n\n{body}"
        with smtplib.SMTP_SSL('smtp.yandex.ru', 465) as server:
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.sendmail(EMAIL_ADDRESS, 'timchenko-mv@yandex.ru', msg.encode('UTF-8'))
        print("Уведомление о заказе успешно отправлено.")
            
    except Exception as e:
        print(f"Критическая ошибка отправки письма: {e}")

    # 5. Отправляем ссылку на оплату обратно на сайт
    return jsonify({"confirmationUrl": confirmation_url})
