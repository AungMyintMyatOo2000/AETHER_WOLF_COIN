import threading
import runpy
from api import app

def run_bot():
    runpy.run_path("main.py", run_name="__main__")

threading.Thread(target=run_bot, daemon=True).start()

app.run(host="0.0.0.0", port=10000)
