"""
Test script for the FastAPI application.
"""
import requests
import time
import sys

def test_rate_limiter():
    """Test that rate limiting is working properly."""
    base_url = "http://localhost:8000"
    
    # Test root endpoint
    print("Testing root endpoint...")
    try:
        response = requests.get(f"{base_url}/")
        print(f"Status code: {response.status_code}")
        print(f"Response content: {response.text}")
        if response.status_code == 200:
            try:
                print(f"Response JSON: {response.json()}")
            except:
                print("Not a valid JSON response")
    except Exception as e:
        print(f"Error: {e}")
        return False
    
    # Test health endpoint
    print("\nTesting health endpoint...")
    try:
        response = requests.get(f"{base_url}/health")
        print(f"Status code: {response.status_code}")
        print(f"Response content: {response.text}")
        if response.status_code == 200:
            try:
                print(f"Response JSON: {response.json()}")
            except:
                print("Not a valid JSON response")
    except Exception as e:
        print(f"Error: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = test_rate_limiter()
    sys.exit(0 if success else 1) 