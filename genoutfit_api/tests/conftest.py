import pytest
from pymongo import MongoClient

@pytest.fixture(scope='session')
def mongo_client():
    client = MongoClient('mongodb://localhost:27017/')
    yield client
    client.close()

@pytest.fixture(scope='function')
def db(mongo_client):
    db = mongo_client['test_database']
    yield db
    mongo_client.drop_database('test_database')