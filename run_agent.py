import subprocess
import time
import os

# تشغيل Ngrok لتعريض المنفذ 5000
print("Starting Ngrok tunnel for port 5000...")
# يجب أن يكون Ngrok مثبتاً ومسجلاً الدخول إليه
# الأمر الافتراضي لـ Ngrok:
ngrok_process = subprocess.Popen(['ngrok', 'http', '5000'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
time.sleep(5) # الانتظار قليلاً حتى يبدأ Ngrok

# تشغيل تطبيق Flask
print("Starting Flask application...")
flask_process = subprocess.Popen(['python3.11', 'app.py'])

print("\nAgent is running. Check Ngrok output for the public URL.")
print("Use the public URL to set up the Facebook Webhook.")
print("Press Ctrl+C to stop both Ngrok and Flask.")

try:
    flask_process.wait()
except KeyboardInterrupt:
    print("\nStopping processes...")
    ngrok_process.terminate()
    flask_process.terminate()
    print("Agent stopped.")
