#!/usr/bin/env python3
"""
Quick API key tester for OpenAI
"""

import requests
import sys


def test_openai_key(api_key):
    """Test an OpenAI API key with a simple request"""

    print(f"🔑 Testing API key: {api_key[:20]}...")

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }

    # Simple test request
    data = {
        'model': 'gpt-3.5-turbo',
        'messages': [{'role': 'user', 'content': 'Test'}],
        'max_tokens': 5
    }

    try:
        response = requests.post(
            'https://api.openai.com/v1/chat/completions',
            headers=headers,
            json=data,
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            message = result['choices'][0]['message']['content']
            print(f"✅ SUCCESS! API key works!")
            print(f"   Model: {result['model']}")
            print(f"   Response: {message}")
            return True
        else:
            print(f"❌ FAILED: HTTP {response.status_code}")
            error_detail = response.json() if response.text else "No details"
            print(f"   Error: {error_detail}")
            return False

    except requests.exceptions.Timeout:
        print(f"❌ TIMEOUT: API request timed out")
        return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False


def main():
    if len(sys.argv) > 1:
        api_key = sys.argv[1]
        test_openai_key(api_key)
    else:
        print("🧪 OpenAI API Key Tester")
        print("=" * 40)
        print()
        print("Usage: python test_api_key.py <your-api-key>")
        print()
        print("Or paste your API key here:")
        api_key = input("API Key: ").strip()

        if api_key:
            print()
            test_openai_key(api_key)
        else:
            print("❌ No API key provided")


if __name__ == "__main__":
    main()