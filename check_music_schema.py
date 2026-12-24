import os
import json
from dotenv import load_dotenv
import replicate

load_dotenv('C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/.env')
client = replicate.Client(api_token=os.getenv('REPLICATE_API_TOKEN'))

m = client.models.get('minimax/music-01')
latest = m.latest_version
props = latest.openapi_schema.get('components', {}).get('schemas', {}).get('Input', {}).get('properties', {})
for k, v in props.items():
    print(f"{k} ({v.get('type')}): {v.get('description', '')}")
