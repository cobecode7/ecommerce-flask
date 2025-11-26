import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-2024')
    MONGO_URI = os.getenv('MONGO_URI', 'mongodb://mongodb:27017/ecommerce')
    SESSION_TYPE = 'filesystem'
