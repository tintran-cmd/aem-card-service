"""
Test script for AEM Card Generator
Usage:
  - Local test (calls generate_card directly): python test_card.py --local
  - Remote API test (calls deployed Render service): python test_card.py --remote <url>
"""

import argparse
import json
import sys
from pathlib import Path

# Test data from Dify
TEST_DATA = {
    "term": "Top 4 Crypto Trends: X Trading, Revolut EURR, Bitlayer Surge, Zcash ETF Live",
    "explanation": "• X adds native crypto trade buttons for SOL, ETH & memecoins\n• Revolut launches EURR stablecoin in EU markets\n• Bitlayer (BTR) #1 trending: +162.29% in 24h\n• Zcash Grayscale ETF goes live amid 60% rally & 8% pullback",
    "day_num": 1,
    "date": "August 26, 2026",
    "day_name": "Tuesday"
}


def test_local():
    """Test generate_card function directly (no API call)"""
    print("=" * 60)
    print("LOCAL TEST: Testing generate_card() directly")
    print("=" * 60)

    # Add current directory to path
    sys.path.insert(0, str(Path(__file__).parent))

    from instagram_definition_card import generate_card

    output_path = "test_card_local.png"

    print(f"\nInput:")
    print(f"  Term: {TEST_DATA['term']}")
    print(f"  Explanation:\n{TEST_DATA['explanation']}")

    try:
        result = generate_card(
            term=TEST_DATA['term'],
            explanation=TEST_DATA['explanation'],
            output_path=output_path,
        )
        print(f"\n[OK] Card generated successfully: {result}")
        return True
    except Exception as e:
        print(f"\n[X] Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_remote(api_url: str):
    """Test deployed API on Render"""
    print("=" * 60)
    print(f"REMOTE TEST: Calling API at {api_url}")
    print("=" * 60)

    import requests

    # Build request payload
    payload = {
        "term": TEST_DATA['term'],
        "explanation": TEST_DATA['explanation'],
    }

    print(f"\nPOST /generate")
    print(f"Payload: {json.dumps(payload, indent=2)}")

    try:
        # Check health first
        health_url = api_url.rstrip('/') + '/health'
        print(f"\nGET /health -> ", end="")
        health_resp = requests.get(health_url, timeout=10)
        print(f"{health_resp.status_code} {health_resp.json()}")

        # Generate card
        print(f"\nPOST /generate -> ", end="")
        resp = requests.post(
            api_url.rstrip('/') + '/generate',
            json=payload,
            timeout=60  # Card generation can take time
        )

        if resp.status_code == 200:
            result = resp.json()
            print(f"[OK] Success!")
            print(f"  Image URL: {result.get('image_url')}")
            print(f"  Term: {result.get('term')}")
            return True
        else:
            print(f"[X] Error {resp.status_code}: {resp.text}")
            return False

    except requests.exceptions.Timeout:
        print("(!) Timeout - the service may be spinning up (Render free tier)")
        print("  Hint: Wait a moment and try again, or check Render dashboard")
        return False
    except Exception as e:
        print("(X) Error:", e)
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test AEM Card Generator")
    parser.add_argument("--local", action="store_true", help="Test locally (no API)")
    parser.add_argument("--remote", metavar="URL", help="Test remote API (e.g., https://your-app.onrender.com)")
    args = parser.parse_args()

    if args.remote:
        success = test_remote(args.remote)
    elif args.local:
        success = test_local()
    else:
        print("Usage:")
        print("  python test_card.py --local                    # Test locally")
        print("  python test_card.py --remote <url>             # Test remote API")
        sys.exit(1)

    sys.exit(0 if success else 1)
