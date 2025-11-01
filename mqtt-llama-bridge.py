import paho.mqtt.client as mqtt
import requests
import json
import logging
import os

# Configuration
MQTT_BROKER = os.getenv("MQTT_BROKER", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC_SUB = os.getenv("MQTT_TOPIC_SUB", "shared-services/llama3dot23b")
LLAMA_URL = os.getenv("LLAMA_URL", "http://llama-cpp:8080/v1/chat/completions")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def query_llama(prompt, system_message=None, temperature=0.1, max_tokens=500):
    """Send a query to the Llama model"""
    messages = []
    
    if system_message:
        messages.append({"role": "system", "content": system_message})
    
    messages.append({"role": "user", "content": prompt})
    
    try:
        response = requests.post(
            LLAMA_URL,
            json={
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens
            },
            timeout=60
        )
        response.raise_for_status()
        
        result = response.json()
        return result['choices'][0]['message']['content']
    
    except Exception as e:
        logger.error(f"Error querying Llama: {e}")
        return f"Error: {str(e)}"

def on_connect(client, userdata, flags, rc):
    """Callback when connected to MQTT broker"""
    if rc == 0:
        logger.info(f"Connected to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        client.subscribe(MQTT_TOPIC_SUB)
        logger.info(f"Subscribed to topic: {MQTT_TOPIC_SUB}")
    else:
        logger.error(f"Failed to connect, return code {rc}")

def on_message(client, userdata, msg):
    """Callback when message received"""
    try:
        logger.info(f"Received message on {msg.topic}")
        
        # Parse the incoming message
        payload = json.loads(msg.payload.decode())
        
        # Extract fields from message
        prompt = payload.get("prompt", payload.get("message", ""))
        response_topic = payload.get("response_topic")
        system_message = payload.get("system_message", None)
        temperature = float(payload.get("temperature", 0.1))
        max_tokens = int(payload.get("max_tokens", 500))
        
        if not prompt:
            logger.warning("No prompt found in message")
            return
        
        if not response_topic:
            logger.warning("No response_topic specified in message")
            return
        
        logger.info(f"Processing prompt: {prompt[:100]}...")
        
        # Query the model
        response = query_llama(
            prompt=prompt,
            system_message=system_message,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Publish response
        response_payload = {
            "prompt": prompt,
            "response": response,
            "model": "llama-3.2-3b"
        }
        
        client.publish(response_topic, json.dumps(response_payload))
        logger.info(f"Published response to {response_topic}")
        
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON in message: {msg.payload}")
    except Exception as e:
        logger.error(f"Error processing message: {e}")

def main():
    """Main function to run the MQTT bridge"""
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    
    try:
        logger.info(f"Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        client.disconnect()
    except Exception as e:
        logger.error(f"Error: {e}")

if __name__ == "__main__":
    main()