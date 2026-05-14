# test_backend.py
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from backend.api import Api

def test_api():
    api = Api()
    
    print("✅ API initialized successfully")
    
    # Test 1: Health
    print("Health:", api.health())
    
    # Test 2: List models
    print("Models:", api.list_models())
    
    # Test 3: Departments
    print("Departments:", api.get_departments())
    
    # Test 4: Login (superadmin)
    result = api.login("admin@companyname.com", "Admin@2024!")
    print("Login test:", result["success"])

if __name__ == "__main__":
    test_api()