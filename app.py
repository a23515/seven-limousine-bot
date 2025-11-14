import os
import json
import requests
import time
import threading
from flask import Flask, request
from gspread import service_account
from gspread.exceptions import APIError

# ==============================================================================
# 1. إعدادات التطبيق
# ==============================================================================

app = Flask(__name__)

# يجب استبدال هذه القيم بقيمك الحقيقية
VERIFY_TOKEN = "MANUS_VERIFY_TOKEN_2025"  # رمز تحقق مؤقت
PAGE_ACCESS_TOKEN = "EAALF8MeR7twBP9sLZBBzNmbTuPAnPZBZCYqpoc7gpftDYKqScrENxSNiQgm9fpcEJaGlyNZASqUpydNBWNi5d8XaskgZC73BX0WhnQR1dQS7Xl7bvfmWdzLBXn3tmJC1wbyzv8D28j5Tjo5daApXlfIXVJT8OumnKQChMVaE3JHP9oZBblSMFPAd4aUwJVtNfcRgZAaPC6mTNLJAZCGgU2QMlnQZD"
# رابط وهمي. يجب استبداله برابط الشيت الحقيقي
GOOGLE_SHEET_URL = "https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit"

# حالة المستخدمين (لتتبع خطوات المحادثة)
user_states = {}

# ==============================================================================
# 2. وظائف Google Sheets
# ==============================================================================

# تهيئة عميل Google Sheets (باستخدام ملف وهمي مؤقت)
try:
    # يجب التأكد من استبدال محتوى client_secret.json بالبيانات الحقيقية
    gc = service_account(filename='client_secret.json')
    print("Google Sheets client initialized.")
except Exception as e:
    print(f"Error initializing Google Sheets client: {e}. Please replace client_secret.json content.")
    gc = None

def open_sheet():
    """يفتح جدول البيانات المحدد."""
    if not gc:
        return None
    try:
        sheet = gc.open_by_url(GOOGLE_SHEET_URL)
        worksheet = sheet.worksheet("Sheet1") # افتراض أن اسم الورقة هو Sheet1
        return worksheet
    except Exception as e:
        print(f"Error opening Google Sheet: {e}")
        return None

def send_to_sheets(trip_data, user_id):
    """يرسل بيانات الرحلة إلى Google Sheet."""
    worksheet = open_sheet()
    if not worksheet:
        return False

    try:
        # ترتيب البيانات: ID, Name, From_City, To_City, Passengers, Bags, Date, Time, Status, Price, Last_Message_Sent
        row = [
            user_id,
            trip_data.get("name", ""),
            trip_data.get("from_city", ""),
            trip_data.get("to_city", ""),
            trip_data.get("passengers", ""),
            trip_data.get("bags", ""),
            trip_data.get("date", ""),
            trip_data.get("time", ""),
            "جديد", # Status
            "", # Price
            "" # Last_Message_Sent
        ]
        worksheet.append_row(row)
        print(f"Data for user {user_id} sent to Google Sheet.")
        return True
    except Exception as e:
        print(f"Error sending data to Google Sheet: {e}")
        return False

def update_sheet_status(row_index, status, price=""):
    """يحدث حالة العميل في الشيت."""
    worksheet = open_sheet()
    if not worksheet:
        return False
    try:
        # تحديث عمود Status (العمود 9)
        worksheet.update_cell(row_index, 9, status)
        # تحديث عمود Price (العمود 10) إذا تم إرسال سعر
        if price:
            worksheet.update_cell(row_index, 10, price)
        return True
    except Exception as e:
        print(f"Error updating sheet status: {e}")
        return False

# ==============================================================================
# 3. منطق المحادثة (Conversation Logic)
# ==============================================================================

def normalize_text(text):
    """لتوحيد النص (إزالة التشكيل والمسافات الزائدة) للمقارنة."""
    return text.strip().lower().replace(" ", "")

def handle_conversation(user_id, text):
    """يدير خطوات المحادثة بناءً على النص المدخل."""
    global user_states

    # تهيئة حالة المستخدم إذا كانت غير موجودة
    if user_id not in user_states:
        user_states[user_id] = {"step": 0, "data": {}}

    state = user_states[user_id]
    step = state["step"]
    normalized = normalize_text(text)
    reply = ""

    # --- السيناريو المقدم من المستخدم ---

    # Step 0: رسالة الترحيب وطلب الاسم
    if step == 0:
        reply = (
            "مرحبًا بحضرتك 👋\n"
            "نورتنا في *Seven Limousine* 🚘 لخدمات النقل والمشاوير.\n"
            "ممكن أعرف اسم حضرتك الكريم؟"
        )
        state["step"] = 1

    # ... (الخطوات من 1 إلى 7 كما هي) ...
    # Step 1: استقبال الاسم وطلب مكان الانطلاق
    elif step == 1:
        state["data"]["name"] = text
        reply = f"تشرفنا بيك يا {text} 🙏، من فضلك ابعت مكان الانطلاق 🚗"
        state["step"] = 2

    # Step 2: استقبال مكان الانطلاق وطلب الوجهة
    elif step == 2:
        state["data"]["from_city"] = text
        reply = "تمام، الوجهة فين إن شاء الله؟ 🎯"
        state["step"] = 3

    # Step 3: استقبال الوجهة وطلب عدد الأفراد
    elif step == 3:
        state["data"]["to_city"] = text
        reply = "كام فرد في الرحلة؟ 👥"
        state["step"] = 4

    # Step 4: استقبال عدد الأفراد وطلب عدد الشنط
    elif step == 4:
        state["data"]["passengers"] = text
        reply = "وعدد الشنط كام يا فندم؟ 🎒"
        state["step"] = 5

    # Step 5: استقبال عدد الشنط وطلب التاريخ
    elif step == 5:
        state["data"]["bags"] = text
        reply = "حضرتك ناوي تسافر إمتى؟ 📅"
        state["step"] = 6

    # Step 6: استقبال التاريخ وطلب الوقت
    elif step == 6:
        state["data"]["date"] = text
        reply = "والساعة كام تقريبًا؟ ⏰"
        state["step"] = 7

    # Step 7: استقبال الوقت وعرض ملخص الحجز
    elif step == 7:
        state["data"]["time"] = text
        trip = state["data"]
        reply = (
            f"برجاء تأكيد الحجز ✅\n\n"
            f"👤 الاسم: {trip.get('name')}\n"
            f"📍 من: {trip.get('from_city')}\n"
            f"🎯 إلى: {trip.get('to_city')}\n"
            f"👥 الأفراد: {trip.get('passengers')}\n"
            f"🎒 الشنط: {trip.get('bags')}\n"
            f"📅 التاريخ: {trip.get('date')}\n"
            f"⏰ الوقت: {trip.get('time')}\n\n"
            f"لو صح اكتب (تأكيد) ✅ أو (لا) للتعديل."
        )
        state["step"] = 8

    # Step 8: تأكيد الحجز أو التعديل
    elif step == 8:
        if "تأكيد" in text or normalized == "تاكيد":
            trip = state["data"]
            # إرسال البيانات إلى Google Sheets
            if send_to_sheets(trip, user_id):
                reply = (
                    "تم تسجيل طلبك بنجاح. سيتم مراجعة البيانات وإرسال عرض السعر إليك في أقرب وقت. شكراً لك! ❤"
                )
                # تغيير حالة المستخدم إلى انتظار السعر
                user_states[user_id]["step"] = 9 # خطوة جديدة: انتظار السعر
                user_states[user_id]["data"]["row_index"] = get_last_row_index(user_id) # حفظ رقم الصف
            else:
                reply = "عذراً، حدث خطأ أثناء تسجيل البيانات. يرجى المحاولة مرة أخرى لاحقاً."
        elif "لا" in text or normalized == "لا":
            reply = "حسناً، ما هو الجزء الذي تود تعديله؟ (الاسم، الانطلاق، الوجهة، الأفراد، الشنط، التاريخ، الوقت)"
            user_states[user_id] = {"step": 1, "data": {}}
        else:
            reply = "من فضلك اكتب (تأكيد) لتأكيد الحجز أو (لا) لو فيه تعديل 🙏"

    # Step 9: انتظار السعر (هذه الخطوة يتم تجاوزها عادةً، لكنها هنا للتعامل مع رسائل العميل أثناء الانتظار)
    elif step == 9:
        if "حجز" in text or normalized == "حجز":
            # العميل يطلب الحجز بعد أن يكون قد استلم السعر (من خلال مراقبة الشيت)
            # هذا المنطق سيتم التعامل معه في وظيفة مراقبة الشيت
            reply = "من فضلك انتظر رسالة عرض السعر أولاً. إذا كنت قد استلمت السعر، يرجى الرد على رسالة السعر لتأكيد الحجز."
        else:
            reply = "شكراً لرسالتك. نحن نعمل حالياً على تجهيز عرض السعر الخاص بك. سنرسله إليك فوراً."

    # Step 10: تأكيد الحجز بعد استلام السعر
    elif step == 10:
        if "حجز" in text or normalized == "حجز" or "تأكيد" in text or normalized == "تاكيد":
            row_index = user_states[user_id]["data"].get("row_index")
            if row_index and update_sheet_status(row_index, "تم الحجز"):
                reply = (
                    "تم تأكيد حجزك بنجاح! ✅\n"
                    "شكراً لاختيارك *Seven Limousine*. سيتم إرسال رسالة تأكيد نهائية إليك قريباً."
                )
                # إعادة تعيين الحالة
                user_states[user_id] = {"step": 0, "data": {}}
            else:
                reply = "عذراً، حدث خطأ أثناء تأكيد الحجز. يرجى التواصل معنا مباشرة."
        else:
            reply = "للتأكيد، يرجى كتابة (حجز) أو (تأكيد)."

    return reply

def get_last_row_index(user_id):
    """وظيفة وهمية للحصول على رقم الصف الذي تم إدخال بيانات العميل فيه."""
    # في التطبيق الحقيقي، يجب أن يتم البحث عن الصف باستخدام user_id
    # لتبسيط الكود، سنفترض أن الصف هو الأخير الذي تم إدخاله + 1 (بما أن الصف الأول هو الرؤوس)
    # يجب تحسين هذه الوظيفة في التطبيق الحقيقي
    worksheet = open_sheet()
    if worksheet:
        return len(worksheet.get_all_values())
    return 0

# ==============================================================================
# 4. وظائف Facebook Messenger
# ==============================================================================

def send_message(recipient_id, message_text):
    """يرسل رسالة نصية إلى العميل عبر Facebook Messenger API."""
    params = {
        "access_token": PAGE_ACCESS_TOKEN
    }
    headers = {
        "Content-Type": "application/json"
    }
    data = json.dumps({
        "recipient": {
            "id": recipient_id
        },
        "message": {
            "text": message_text
        }
    })
    r = requests.post("https://graph.facebook.com/v18.0/me/messages", params=params, headers=headers, data=data)
    if r.status_code != 200:
        print(f"Error sending message to {recipient_id}: {r.text}")
    else:
        print(f"Message sent to {recipient_id}")

# ==============================================================================
# 5. منطق مراقبة الشيت (Polling Thread)
# ==============================================================================

def sheet_monitor():
    """يراقب Google Sheet بحثاً عن تحديثات الأسعار."""
    print("Sheet monitor thread started.")
    while True:
        try:
            worksheet = open_sheet()
            if worksheet:
                # الحصول على جميع البيانات
                data = worksheet.get_all_values()
                # الصف الأول هو رؤوس الأعمدة، نبدأ من الصف الثاني (index 1)
                for i, row in enumerate(data[1:], start=2):
                    # ترتيب الأعمدة: ID(0), Name(1), ..., Status(8), Price(9), Last_Message_Sent(10)
                    user_id = row[0]
                    status = row[8]
                    price = row[9]
                    last_message = row[10]
                    row_index = i # رقم الصف في الشيت (1-based)

                    # 1. حالة إرسال السعر (الموظف أدخل السعر)
                    if status == "جديد" and price and last_message != "Price Sent":
                        # إرسال عرض السعر والإقناع
                        message = (
                            f"يسعدنا أن نقدم لك عرض السعر لرحلتك:\n"
                            f"💰 السعر: {price} جنيه مصري.\n\n"
                            f"هذا السعر يشمل كل شيء، ونضمن لك سيارة مريحة وسائق محترف.\n"
                            f"للحجز، يرجى الرد بكلمة (حجز) أو (تأكيد) الآن!"
                        )
                        send_message(user_id, message)

                        # تحديث حالة الشيت والرسالة الأخيرة
                        worksheet.update_cell(row_index, 9, "قيد المتابعة") # Status
                        worksheet.update_cell(row_index, 11, "Price Sent") # Last_Message_Sent

                        # تحديث حالة المستخدم في التطبيق
                        if user_id in user_states:
                            user_states[user_id]["step"] = 10 # انتظار تأكيد الحجز
                            user_states[user_id]["data"]["row_index"] = row_index

                    # 2. حالة تأكيد الحجز (الموظف قام بتأكيد الحجز)
                    elif status == "تم الحجز" and last_message != "Booking Confirmed":
                        # إرسال رسالة تأكيد الحجز النهائية
                        message = (
                            f"تهانينا يا {row[1]}! 🎉\n"
                            f"تم تأكيد حجزك بنجاح لرحلة {row[2]} إلى {row[3]} بتاريخ {row[6]} الساعة {row[7]}.\n"
                            f"سيتم التواصل معك من فريقنا قبل الموعد بوقت كاف. شكراً لاختيارك Seven Limousine."
                        )
                        send_message(user_id, message)

                        # تحديث حالة الشيت والرسالة الأخيرة
                        worksheet.update_cell(row_index, 9, "مؤكد") # Status
                        worksheet.update_cell(row_index, 11, "Booking Confirmed") # Last_Message_Sent

            # الانتظار قبل التحقق مرة أخرى (كل 10 ثوانٍ)
            time.sleep(10)

        except Exception as e:
            print(f"Error in sheet monitor: {e}")
            time.sleep(30) # انتظار أطول في حالة حدوث خطأ

# ==============================================================================
# 6. مسارات Flask (Webhooks)
# ==============================================================================

@app.route('/', methods=['GET'])
def verify():
    """مسار التحقق من Webhook لفيسبوك."""
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.challenge"):
        if not request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return "Verification token mismatch", 403
        return request.args["hub.challenge"], 200
    return "Hello World", 200

@app.route('/', methods=['POST'])
def webhook():
    """مسار استقبال الرسائل من فيسبوك."""
    data = request.get_json()
    log(data)

    if data["object"] == "page":
        for entry in data["entry"]:
            for messaging_event in entry["messaging"]:
                if messaging_event.get("message"):
                    sender_id = messaging_event["sender"]["id"]
                    message_text = messaging_event["message"]["text"]

                    # معالجة المحادثة والحصول على الرد
                    response_text = handle_conversation(sender_id, message_text)

                    # إرسال الرد إلى العميل
                    send_message(sender_id, response_text)

    return "ok", 200

def log(message):
    """وظيفة بسيطة لتسجيل الرسائل."""
    print(message)

# ==============================================================================
# 7. تشغيل التطبيق
# ==============================================================================

if __name__ == "__main__":
    # بدء خيط مراقبة الشيت
    if gc:
        monitor_thread = threading.Thread(target=sheet_monitor)
        monitor_thread.daemon = True
        monitor_thread.start()

    # تشغيل تطبيق Flask
    print("Starting Flask app on port 5000...")
    # يجب أن يكون debug=False عند التشغيل الفعلي لتجنب مشاكل الخيوط
    app.run(host='0.0.0.0', port=5000, debug=False)
