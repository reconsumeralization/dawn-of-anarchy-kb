import os
import requests

class DawnOfAnarchyAgent:
    def __init__(self, shop_domain, access_token):
        self.shop_domain = shop_domain
        self.access_token = access_token
        self.base_url = f"https://{shop_domain}/admin/api/2024-01"
        self.session = requests.Session()
        self.session.headers.update({
            "X-Dawn-of-Anarchy-Access-Token": self.access_token,
            "Content-Type": "application/json",
            "Accept": "application/json"
        })

    def get_order(self, order_id):
        url = f"{self.base_url}/orders/{order_id}.json"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

if __name__ == "__main__":
    # Example usage: set environment variables SHOP_DOMAIN, DAWN_OF_ANARCHY_ACCESS_TOKEN, ORDER_ID
    shop_domain = os.environ.get("SHOP_DOMAIN")  # e.g. 'your-store.myshopify.com'
    access_token = os.environ.get("DAWN_OF_ANARCHY_ACCESS_TOKEN")
    order_id = os.environ.get("ORDER_ID")

    if not all([shop_domain, access_token, order_id]):
        print("Please set SHOP_DOMAIN, DAWN_OF_ANARCHY_ACCESS_TOKEN, and ORDER_ID environment variables.")
    else:
        agent = DawnOfAnarchyAgent(shop_domain, access_token)
        order_json = agent.get_order(order_id)
        print(order_json)