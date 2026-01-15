
import paho.mqtt.client as mqtt
import json
import time
import threading

# 🔴 CONFIGURATION
SERVO_PINS = [17, 27, 22, 23]  # GPIO pins for up to 4 servos
BROKER_IPS = ["100.125.45.22", "100.102.90.88", "100.83.109.123"]
TOPIC_COMMAND = "nidar/servo/command"
TOPIC_STATUS = "nidar/servo/status"

servo_index = 0
payloads_dropped = 0

try:
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    GPIO_AVAILABLE = True
    print("✅ RPi.GPIO Loaded")
except ImportError:
    GPIO_AVAILABLE = False
    print("⚠️ RPi.GPIO not found - Servo will be simulated")

def drop_payload():
    global servo_index, payloads_dropped
    
    # We cycle through pins: 0..3
    if servo_index >= len(SERVO_PINS):
        print("⚠️ All servos used! Resetting index (Manual Refill?)")
        servo_index = 0

    pin = SERVO_PINS[servo_index]
    print(f"📦 DROPPING PAYLOAD #{payloads_dropped+1} on PIN {pin}")

    if GPIO_AVAILABLE:
        try:
            GPIO.setup(pin, GPIO.OUT)
            pwm = GPIO.PWM(pin, 50)  # 50Hz
            pwm.start(2.5)  # 0 deg (Locked)
            time.sleep(0.5)
            pwm.ChangeDutyCycle(7.5) # 90 deg (Open)
            time.sleep(1.0) 
            pwm.ChangeDutyCycle(2.5) # Lock again
            pwm.stop()
        except Exception as e:
            print(f"❌ GPIO Error: {e}")
    else:
        print(f"   (Simulated PWM on Pin {pin})")
    
    servo_index = (servo_index + 1) % len(SERVO_PINS)
    payloads_dropped += 1
    publish_status()

def publish_status():
    status = {
        "dropped": payloads_dropped,
        "next_servo_index": servo_index,
        "gpio_available": GPIO_AVAILABLE
    }
    for c in mqtt_clients:
        if c.is_connected():
            c.publish(TOPIC_STATUS, json.dumps(status))

mqtt_clients = []

def on_message(client, userdata, msg):
    try:
        payload = msg.payload.decode()
        print(f"📩 CMD: {payload}")
        data = json.loads(payload)
        
        if data.get("action") == "DROP_PAYLOAD":
            drop_payload()
        elif data.get("action") == "RESET_COUNT":
            global payloads_dropped, servo_index
            payloads_dropped = 0
            servo_index = 0
            publish_status()
            print("🔄 Counter Reset")
            
    except Exception as e:
        print(f"Error handling message: {e}")

def setup_mqtt():
    for ip in BROKER_IPS:
        try:
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            c.on_message = on_message
            c.connect_async(ip, 1883, 60)
            c.loop_start()
            c.subscribe(TOPIC_COMMAND)
            mqtt_clients.append(c)
            print(f"✅ MQTT Client connected to {ip}")
        except: pass

if __name__ == "__main__":
    print("🔧 SERVO CONTROLLER STARTED")
    setup_mqtt()
    
    while True:
        time.sleep(1)
