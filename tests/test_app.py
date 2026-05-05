import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'hello_world'))

import app

def test_cache():
    event = {'queryStringParameters': {'location': 'London'}}
    
    response1 = app.lambda_handler(event, None)
    body1 = json.loads(response1['body'])
    assert body1['cached'] == False
    
    response2 = app.lambda_handler(event, None)
    body2 = json.loads(response2['body'])
    assert body2['cached'] == True
    
    print("Cache test passed")

def test_location():
    event = {'queryStringParameters': {'location': 'Tokyo'}}
    response = app.lambda_handler(event, None)
    assert response['statusCode'] == 200
    body = json.loads(response['body'])
    assert 'temperature_c' in body
    assert 'condition' in body
    assert 'humidity_pct' in body
    assert 'wind_kph' in body
    assert 'sources' in body
    assert len(body['sources']) == 3
    print("Location test passed")

def test_no_location():
    event = {'queryStringParameters': None}
    response = app.lambda_handler(event, None)
    assert response['statusCode'] == 200
    body = json.loads(response['body'])
    assert body['location'] == 'London'
    print("Default location test passed")

if __name__ == '__main__':
    test_cache()
    test_location()
    test_no_location()
    print("All tests passed")