from pymongo import MongoClient
from bson.objectid import ObjectId
import os
import time

class Database:
    def __init__(self):
        mongo_uri = os.getenv('MONGO_URI', 'mongodb://mongodb:27017/ecommerce')
        self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client['ecommerce']
        
    def get_collection(self, name):
        return self.db[name]

db = Database()

class Product:
    def __init__(self):
        self.collection = db.get_collection('products')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_all(self, limit=None, skip=0):
        cursor = self.collection.find().sort('created_at', -1)
        if skip: cursor = cursor.skip(skip)
        if limit: cursor = cursor.limit(limit)
        return list(cursor)
    
    def get_by_id(self, product_id):
        try:
            return self.collection.find_one({'_id': ObjectId(product_id)})
        except:
            return None
    
    def search(self, query):
        return list(self.collection.find({
            '$or': [
                {'name': {'$regex': query, '$options': 'i'}},
                {'description': {'$regex': query, '$options': 'i'}}
            ]
        }))
    
    def get_by_category(self, category):
        return list(self.collection.find({'category': category}))
    
    def get_related_products(self, product_id, category, limit=4):
        return list(self.collection.find({
            '_id': {'$ne': ObjectId(product_id)},
            'category': category
        }).limit(limit))

class User:
    def __init__(self):
        self.collection = db.get_collection('users')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_by_email(self, email):
        return self.collection.find_one({'email': email})
    
    def get_by_id(self, user_id):
        try:
            return self.collection.find_one({'_id': ObjectId(user_id)})
        except:
            return None

class Order:
    def __init__(self):
        self.collection = db.get_collection('orders')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_by_user(self, user_id):
        try:
            return list(self.collection.find({'user_id': ObjectId(user_id)}).sort('created_at', -1))
        except:
            return []
    
    def get_all(self):
        return list(self.collection.find().sort('created_at', -1))
    
    def update_status(self, order_id, status):
        return self.collection.update_one(
            {'_id': ObjectId(order_id)},
            {'$set': {'status': status}}
        )
