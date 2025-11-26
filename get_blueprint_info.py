import requests
import json
import os
from pathlib import Path


def load_env_file(env_path=".env"):
    """Load environment variables from .env file"""
    env_file = Path(env_path)
    if not env_file.exists():
        return {}
    
    env_vars = {}
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                env_vars[key.strip()] = value.strip()
    return env_vars


# Load API credentials from .env file
env_vars = load_env_file()
access_token = env_vars.get('PRINTIFY_ACCESS_TOKEN') or os.getenv('PRINTIFY_ACCESS_TOKEN')

if not access_token:
    print("❌ Error: Missing Printify API credentials.")
    print("Please create a .env file with:")
    print("PRINTIFY_ACCESS_TOKEN=your_token_here")
    print("\nGet your credentials from: https://printify.com/app/account/api")
    exit(1)

base_url = "https://api.printify.com/v1"
headers = {
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json"
}

def get_all_blueprints():
    """Get all available blueprints"""
    url = f"{base_url}/catalog/blueprints.json"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        blueprints = response.json()
        print("Available Blueprints:")
        print("-" * 50)
        for blueprint in blueprints:
            print(f"ID: {blueprint['id']} - {blueprint['title']} - {blueprint['description']}")
        return blueprints
    else:
        print(f"Error fetching blueprints: {response.text}")
        return None

def get_blueprint_details(blueprint_id):
    """Get detailed information about a specific blueprint"""
    url = f"{base_url}/catalog/blueprints/{blueprint_id}.json"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching blueprint details: {response.text}")
        return None

def get_print_providers_for_blueprint(blueprint_id):
    """Get print providers for a specific blueprint"""
    url = f"{base_url}/catalog/blueprints/{blueprint_id}/print_providers.json"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching print providers: {response.text}")
        return None

def get_variants_for_blueprint_and_provider(blueprint_id, print_provider_id):
    """Get variants for a specific blueprint and print provider combination"""
    url = f"{base_url}/catalog/blueprints/{blueprint_id}/print_providers/{print_provider_id}/variants.json"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching variants: {response.text}")
        return None

if __name__ == "__main__":
    print("=== PRINTIFY BLUEPRINT EXPLORER ===\n")
    
    # Step 1: Get all blueprints
    blueprints = get_all_blueprints()
    
    if blueprints:
        print("\n" + "="*60)
        blueprint_id = input("\nEnter a Blueprint ID to explore (e.g., 706 for t-shirts): ")
        
        try:
            blueprint_id = int(blueprint_id)
            
            # Step 2: Get blueprint details
            blueprint_details = get_blueprint_details(blueprint_id)
            if blueprint_details:
                print(f"\n--- Blueprint Details for ID {blueprint_id} ---")
                print(f"Title: {blueprint_details['title']}")
                print(f"Description: {blueprint_details['description']}")
                print(f"Brand: {blueprint_details['brand']}")
                print(f"Model: {blueprint_details['model']}")
            
            # Step 3: Get print providers
            print(f"\n--- Print Providers for Blueprint {blueprint_id} ---")
            providers = get_print_providers_for_blueprint(blueprint_id)
            if providers:
                for provider in providers:
                    print(f"Provider ID: {provider['id']} - {provider['title']}")
                
                print("\n" + "="*60)
                provider_id = input("\nEnter a Print Provider ID to see variants: ")
                
                try:
                    provider_id = int(provider_id)
                    
                    # Step 4: Get variants
                    print(f"\n--- Variants for Blueprint {blueprint_id} with Provider {provider_id} ---")
                    variants = get_variants_for_blueprint_and_provider(blueprint_id, provider_id)
                    if variants:
                        print("\nAvailable Variants:")
                        print("-" * 40)
                        for variant in variants['variants']:
                            print(f"Variant ID: {variant['id']}")
                            print(f"  Title: {variant['title']}")
                            if 'options' in variant:
                                for option_type, option_value in variant['options'].items():
                                    print(f"  {option_type}: {option_value}")
                            print(f"  Available for print areas: {variant.get('available_for_print_areas', 'N/A')}")
                            print("-" * 40)
                        
                        # Save the information for easy reference
                        output_data = {
                            'blueprint_id': blueprint_id,
                            'print_provider_id': provider_id,
                            'variants': variants['variants']
                        }
                        
                        with open('blueprint_info.json', 'w') as f:
                            json.dump(output_data, f, indent=2)
                        
                        print(f"\n✅ Blueprint information saved to 'blueprint_info.json'")
                        print(f"\nTo use in your run.py script:")
                        print(f"- blueprint_id: {blueprint_id}")
                        print(f"- print_provider_id: {provider_id}")
                        print(f"- Choose variant IDs from the list above")
                        
                except ValueError:
                    print("Please enter a valid provider ID number")
        except ValueError:
            print("Please enter a valid blueprint ID number")