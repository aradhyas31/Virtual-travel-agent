#!/usr/bin/env python3
"""
Test Amadeus API credentials
"""
import os
import sys
import urllib.request
import json
from dotenv import load_dotenv

load_dotenv()

client_id = os.getenv('AMADEUS_CLIENT_ID', '').strip()
client_secret = os.getenv('AMADEUS_CLIENT_SECRET', '').strip()

print("=" * 60)
print("Amadeus API Credential Test")
print("=" * 60)
print()

print("1. Checking environment variables...")
if not client_id:
    print("   ✗ AMADEUS_CLIENT_ID is not set")
    sys.exit(1)
if not client_secret:
    print("   ✗ AMADEUS_CLIENT_SECRET is not set")
    sys.exit(1)

print(f"   ✓ AMADEUS_CLIENT_ID: {client_id[:8]}...{client_id[-4:]} (length: {len(client_id)})")
print(f"   ✓ AMADEUS_CLIENT_SECRET: {client_secret[:4]}...{client_secret[-2:]} (length: {len(client_secret)})")
print()

# Test both production and test endpoints
for env_name, base_url in [("Production", "https://api.amadeus.com"), ("Test", "https://test.api.amadeus.com")]:
    print(f"2. Testing {env_name} endpoint...")
    try:
        body = f'grant_type=client_credentials&client_id={client_id}&client_secret={client_secret}'
        req = urllib.request.Request(
            f'{base_url}/v1/security/oauth2/token',
            data=body.encode(),
            method='POST',
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            token = data.get('access_token')
            if token:
                print(f"   ✓ Token obtained from {env_name}!")
                print(f"   Token: {token[:30]}...")
                print(f"   Expires in: {data.get('expires_in', 'N/A')} seconds")
                print()
                print(f"3. Testing flight search on {env_name}...")
                try:
                    req2 = urllib.request.Request(
                        f'{base_url}/v2/shopping/flight-offers?originLocationCode=DEL&destinationLocationCode=JAI&departureDate=2026-03-15&adults=1&max=3',
                        method='GET',
                        headers={'Authorization': f'Bearer {token}'},
                    )
                    with urllib.request.urlopen(req2, timeout=15) as resp2:
                        flight_data = json.loads(resp2.read().decode())
                        offers = flight_data.get('data', [])
                        print(f"   ✓ Flight search successful!")
                        print(f"   Found {len(offers)} offers")
                        if offers:
                            first = offers[0]
                            price = first.get('price', {})
                            print(f"   Cheapest: {price.get('grandTotal')} {price.get('currency')}")
                        print()
                        print(f"✓✓✓ SUCCESS! Your credentials work on {env_name} endpoint")
                        print(f"Add this to your .env: AMADEUS_HOSTNAME={base_url}")
                        sys.exit(0)
                except urllib.error.HTTPError as e:
                    print(f"   ✗ Flight search failed: HTTP {e.code}")
                    print(f"   Response: {e.read().decode()[:200]}")
                except Exception as e:
                    print(f"   ✗ Flight search error: {e}")
            else:
                print(f"   ✗ No token in response from {env_name}")
    except urllib.error.HTTPError as e:
        print(f"   ✗ HTTP {e.code}: {e.reason}")
        error_body = e.read().decode()
        try:
            error_data = json.loads(error_body)
            print(f"   Error: {error_data.get('error')}")
            print(f"   Description: {error_data.get('error_description')}")
        except:
            print(f"   Response: {error_body[:200]}")
    except Exception as e:
        print(f"   ✗ Connection error: {e}")
    print()

print("=" * 60)
print("TROUBLESHOOTING:")
print("1. Verify your credentials at https://developers.amadeus.com/my-apps")
print("2. Make sure you're using the Self-Service API (not Enterprise)")
print("3. Check if your app is in Test or Production mode")
print("4. For Test credentials, you may need to set:")
print("   AMADEUS_HOSTNAME=https://test.api.amadeus.com")
print("5. Make sure there are no extra spaces or quotes in .env")
print("=" * 60)
