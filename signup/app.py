import json
import os
import time
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource('dynamodb')
apigw = boto3.client('apigateway')

FREE_PLAN_NAME = os.environ.get('FREE_PLAN_NAME', 'free-tier')
USERS_TABLE = os.environ['USERS_TABLE']

def _get_free_plan_id():
    paginator = apigw.get_paginator('get_usage_plans')
    for page in paginator.paginate():
        for plan in page['items']:
            if plan['name'] == FREE_PLAN_NAME:
                return plan['id']
    raise RuntimeError(f"Usage plan '{FREE_PLAN_NAME}' not found")

FREE_USAGE_PLAN_ID = _get_free_plan_id()

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
}

def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body') or '{}')
    except json.JSONDecodeError:
        return resp(400, {"message": "Invalid JSON body"})

    name = (body.get('name') or '').strip()
    email = (body.get('email') or '').strip().lower()

    if not name or not email:
        return resp(400, {"message": "name and email are required"})
    if '@' not in email:
        return resp(400, {"message": "Invalid email address"})

    table = dynamodb.Table(USERS_TABLE)

    existing = table.get_item(Key={'email': email}).get('Item')
    if existing:
        return resp(409, {
            "message": "Email already registered",
            "api_key": existing['api_key_value'],
            "plan": existing['plan'],
            "email": email,
        })

    key = apigw.create_api_key(name=email, enabled=True)
    apigw.create_usage_plan_key(
        usagePlanId=FREE_USAGE_PLAN_ID,
        keyId=key['id'],
        keyType='API_KEY',
    )

    table.put_item(Item={
        'email': email,
        'name': name,
        'api_key_id': key['id'],
        'api_key_value': key['value'],
        'plan': 'free',
        'created_at': int(time.time()),
    })

    return resp(200, {
        "api_key": key['value'],
        "plan": "free",
        "email": email,
    })


def resp(status, body):
    return {
        "statusCode": status,
        "headers": CORS_HEADERS,
        "body": json.dumps(body),
    }
