import requests
import os
import dotenv
import json

dotenv.load_dotenv()

video_server = os.getenv("AI_SERVER")
llm_server = os.getenv("LLM_SERVER")

url = f"{video_server}/analyze/upload"

payload = {
    'user_criteria': 'Dogs vs Cats Video. Showing Dogs being scared while ...',
    'use_audio': 'true',
    'extract_timestamps': 'true',
    'debug': 'true'
}
files = [
    ('video', ('dog_v_cat.mp4', open('/home/roshan/movieEditor/dog_v_cat.mp4', 'rb'), 'application/octet-stream'))
]

headers = {
}

response = requests.post(url, headers=headers, data=payload, files=files)

if response.status_code != 200:
    print(response.text)
    exit(1)

video_json = json.loads(response.text)

headers = {
    'Content-Type': 'application/json'
}
payload = {
    "model": "llama3.1",
    "messages": [
        {   
            "role": "user", 
            "content": f"explain this \n {video_json['analysis']} \n\n {video_json['chunks_of_interest']}"
        }
    ],
    "stream": False
}

url = f"{llm_server}/api/chat"

response = requests.post(url, headers=headers, json=payload)

print("=== DEBUG: Raw Response ===")
print(f"Status Code: {response.status_code}")
print(f"Response Text (first 500 chars): {response.text[:500]}")
print("=== END DEBUG ===")

res_json = json.loads(response.text)

if response.status_code != 200:
    print(response.text)
    exit(1)

print(res_json['message']['content'])



