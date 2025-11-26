#!/usr/bin/env python3
"""
Printify Product Uploader - Folder-Driven Version
Creates products by scanning a folder for design files instead of using CSV data.

Usage:
    python run_folder_uploader.py --product comfort_colors_1717
    python run_folder_uploader.py --product lane_seven_LS14004 --city Atlanta
    python run_folder_uploader.py --list-configs
"""

import argparse
import base64
import glob
import json
import os
import re
import requests
import sys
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


class PrintifyUploader:
    def __init__(self, config_file="product_config.json"):
        """Initialize the uploader with configuration from JSON file and environment variables"""
        # Load environment variables from .env file
        env_vars = load_env_file()
        
        # Load configuration from JSON
        with open(config_file, 'r') as f:
            self.config = json.load(f)
        
        # Get API credentials from environment variables or raise error
        access_token = env_vars.get('PRINTIFY_ACCESS_TOKEN') or os.getenv('PRINTIFY_ACCESS_TOKEN')
        shop_id = env_vars.get('PRINTIFY_SHOP_ID') or os.getenv('PRINTIFY_SHOP_ID')
        
        if not access_token or not shop_id:
            raise Exception(
                "Missing Printify API credentials. Please create a .env file with:\n"
                "PRINTIFY_ACCESS_TOKEN=your_token_here\n"
                "PRINTIFY_SHOP_ID=your_shop_id_here"
            )
        
        self.base_url = "https://api.printify.com/v1"
        self.upload_url = f"{self.base_url}/uploads/images.json"
        self.product_url = f"{self.base_url}/shops/{shop_id}/products.json"
        
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
    
    def upload_image(self, file_path, file_name):
        """Upload image to Printify media library"""
        try:
            with open(file_path, "rb") as img_file:
                img_b64 = base64.b64encode(img_file.read()).decode('utf-8')
            
            data = {
                "file_name": file_name,
                "contents": img_b64
            }
            
            response = requests.post(self.upload_url, headers=self.headers, json=data)
            if response.status_code == 200:
                response_data = response.json()
                image_id = response_data["id"]
                print(f"        🔍 DEBUG: Printify returned image ID {image_id} for file {file_name}")
                return image_id
            else:
                raise Exception(f"Failed to upload image: {response.text}")
        except FileNotFoundError:
            raise Exception(f"Image file not found: {file_path}")
    
    def create_variants_config(self, available_variants):
        """Create variants configuration for API - only for available variants"""
        variants = []
        for variant in available_variants:
            variants.append({
                "id": variant["id"],
                "price": variant["price"],
                "is_enabled": True
            })
        return variants
    
    def create_print_areas_config(self, available_variants, variant_images):
        """Create print areas with individual variant configurations and images"""
        print_areas = []
        
        # Create individual print areas for each available variant since each has a different image
        for variant in available_variants:
            variant_id = variant["id"]
            if variant_id not in variant_images:
                continue
                
            print_area = {
                "variant_ids": [variant_id],  # Each variant gets its own print area
                "placeholders": [
                    {
                        "position": "front",
                        "images": [
                            {
                                "id": variant_images[variant_id],  # Color-specific image
                                **variant["image_properties"]  # Variant-specific positioning
                            }
                        ]
                    }
                ]
            }
            print_areas.append(print_area)
        
        return print_areas
    
    def list_available_configs(self):
        """List all available product configurations"""
        print("Available product configurations:")
        for key, config in self.config["product_configs"].items():
            variant_count = len(config["variants"])
            print(f"  • {key}: {config['name']} ({variant_count} variants)")
    
    def get_config_details(self, product_config_key):
        """Get details about a specific configuration"""
        if product_config_key not in self.config["product_configs"]:
            return None
        
        config = self.config["product_configs"][product_config_key]
        return {
            "name": config["name"],
            "blueprint_id": config["blueprint_id"],
            "print_provider_id": config["print_provider_id"],
            "variant_count": len(config["variants"]),
            "variants": [(v["color"], v["size"], f"${v['price']/100:.2f}") for v in config["variants"]]
        }


class FolderPrintifyUploader(PrintifyUploader):
    """Extended uploader that processes folders instead of CSV files"""
    
    def __init__(self, config_file="product_config.json"):
        super().__init__(config_file)
    
    
    def extract_city_name_from_filename(self, filename, file_pattern):
        """Extract city name from filename using the file pattern"""
        # Convert pattern like "{city_name}_{image_color}_Norman_Fat.png" to regex
        # Escape special regex characters and replace placeholders
        pattern = re.escape(file_pattern)
        pattern = pattern.replace(r"\{city_name\}", r"([^_]+)")
        pattern = pattern.replace(r"\{image_color\}", r"[^_]+")
        pattern = f"^{pattern}$"
        
        match = re.match(pattern, filename)
        if match:
            return match.group(1)
        return None
    
    def extract_image_color_from_filename(self, filename, file_pattern):
        """Extract image color from filename using the file pattern"""
        # Convert pattern like "{city_name}_{image_color}_Norman_Fat.png" to regex
        pattern = re.escape(file_pattern)
        pattern = pattern.replace(r"\{city_name\}", r"[^_]+")
        pattern = pattern.replace(r"\{image_color\}", r"([^_]+)")
        pattern = f"^{pattern}$"
        
        match = re.match(pattern, filename)
        if match:
            return match.group(1)
        return None
    
    def scan_folder_for_cities(self, folder_path, product_config):
        """Scan folder and find all cities based on file patterns"""
        file_pattern = product_config.get("file_pattern", "{city_name}_{image_color}_Norman_Fat.png")
        
        if not os.path.exists(folder_path):
            raise Exception(f"Design folder not found: {folder_path}")
        
        print(f"🔍 Scanning folder: {folder_path}")
        print(f"📋 Looking for pattern: {file_pattern}")
        
        # Find all files matching the pattern
        pattern_for_glob = file_pattern.replace("{city_name}", "*").replace("{image_color}", "*")
        search_pattern = os.path.join(folder_path, pattern_for_glob)
        matching_files = glob.glob(search_pattern)
        
        print(f"📁 Found {len(matching_files)} matching files")
        
        # Extract unique city names
        cities = set()
        city_files = {}  # Track which files belong to each city
        
        for file_path in matching_files:
            filename = os.path.basename(file_path)
            city_name = self.extract_city_name_from_filename(filename, file_pattern)
            
            if city_name:
                cities.add(city_name)
                if city_name not in city_files:
                    city_files[city_name] = []
                city_files[city_name].append(filename)
        
        print(f"🏙️  Found {len(cities)} unique cities: {', '.join(sorted(cities))}")
        
        # Show files for each city
        for city in sorted(cities):
            print(f"  📍 {city}: {len(city_files[city])} files")
            for filename in sorted(city_files[city]):
                image_color = self.extract_image_color_from_filename(filename, file_pattern)
                print(f"    - {filename} (color: {image_color})")
        
        return sorted(cities), city_files
    
    def get_available_image_colors_for_city(self, folder_path, city_name, product_config):
        """Get available image colors for a specific city"""
        file_pattern = product_config.get("file_pattern", "{city_name}_{image_color}_Norman_Fat.png")
        
        # Find files for this specific city
        pattern_for_city = file_pattern.replace("{city_name}", city_name).replace("{image_color}", "*")
        search_pattern = os.path.join(folder_path, pattern_for_city)
        matching_files = glob.glob(search_pattern)
        
        image_colors = []
        for file_path in matching_files:
            filename = os.path.basename(file_path)
            image_color = self.extract_image_color_from_filename(filename, file_pattern)
            if image_color and image_color not in image_colors:
                image_colors.append(image_color)
        
        return sorted(image_colors)
    
    def create_product_from_folder(self, folder_path, city_name, product_config_key):
        """Create a product for a specific city using folder-based file detection"""
        if product_config_key not in self.config["product_configs"]:
            raise Exception(f"Product configuration '{product_config_key}' not found")
        
        product_config = self.config["product_configs"][product_config_key]
        
        print(f"  📤 Processing city: {city_name}")
        
        # Get available image colors for this city
        available_image_colors = self.get_available_image_colors_for_city(folder_path, city_name, product_config)
        print(f"    🎨 Found image colors: {', '.join(available_image_colors)}")
        
        # Check which variants can be created based on available images
        possible_variants = []
        missing_colors = []
        
        for variant in product_config["variants"]:
            if variant["image_color"] in available_image_colors:
                possible_variants.append(variant)
            else:
                missing_colors.append(variant["image_color"])
        
        if not possible_variants:
            print(f"    ❌ No variants can be created - missing all required colors: {', '.join(set(missing_colors))}")
            return False, "No variants available for this city"
        
        if missing_colors:
            unique_missing = sorted(set(missing_colors))
            print(f"    ⚠️  Missing colors {', '.join(unique_missing)} - will create {len(possible_variants)} variants instead of {len(product_config['variants'])}")
        
        # Create a mock row data for the existing upload logic
        title_template = product_config.get("title_template", "{city_name} - {product_name}")
        product_title = title_template.format(city_name=city_name, product_name=product_config['name'])
        
        mock_row = {
            'title': product_title,
            'description': f"Custom {product_config['name']} for {city_name}",
            'tags': f"{city_name}, custom, apparel",
            'local_path': os.path.join(folder_path, f"{city_name}_placeholder.png")
        }
        
        # Upload images and create variants using existing logic
        variant_images, available_variants = self.upload_variant_images_from_folder(
            folder_path, city_name, product_config
        )
        
        if not variant_images:
            return False, "No variant images could be uploaded"
        
        print(f"    ✅ {len(variant_images)} variant images uploaded successfully")
        
        # Create product data
        product_data = {
            "title": mock_row['title'],
            "description": mock_row['description'],
            "tags": mock_row['tags'].split(', '),
            "blueprint_id": product_config["blueprint_id"],
            "print_provider_id": product_config["print_provider_id"],
            "variants": self.create_variants_config(available_variants),
            "print_areas": self.create_print_areas_config(available_variants, variant_images)
        }
        
        print(f"    🎨 Creating product with {len(available_variants)} variants...")
        
        # Make API request
        response = self.make_product_request(product_data)
        
        if response['success']:
            print(f"    ✅ Product created successfully!")
            if 'product_id' in response:
                print(f"    🔗 Product URL: https://printify.com/app/products/{response['product_id']}")
            return True, "Product created successfully!"
        else:
            print(f"    ❌ {response['message']}")
            return False, response['message']
    
    def upload_variant_images_from_folder(self, folder_path, city_name, product_config):
        """Upload images for variants based on folder scanning"""
        file_pattern = product_config.get("file_pattern", "{city_name}_{image_color}_Norman_Fat.png")
        
        variant_images = {}
        available_variants = {}
        processed_images = set()
        uploaded_image_ids = {}
        
        # Group variants by their image_color
        image_color_groups = {}
        for variant in product_config["variants"]:
            image_color = variant["image_color"]
            if image_color not in image_color_groups:
                image_color_groups[image_color] = []
            image_color_groups[image_color].append(variant)
        
        # For each image color that has variants assigned to it
        for image_color, variants_for_color in image_color_groups.items():
            # Check if we have a file for this image color
            image_filename = file_pattern.format(city_name=city_name, image_color=image_color)
            image_path = os.path.join(folder_path, image_filename)
            
            if not os.path.exists(image_path):
                print(f"    ⚠️  Image color '{image_color}' not found at {image_path} - skipping {len(variants_for_color)} variants")
                continue
            
            variant_colors = [v["color"] for v in variants_for_color]
            print(f"    🔗 Mapping {image_color} image → {', '.join(variant_colors)} variants")
            
            if image_filename not in processed_images:
                print(f"    📤 Uploading {image_color} image: {image_filename}")
                try:
                    image_id = self.upload_image(image_path, image_filename)
                    processed_images.add(image_filename)
                    
                    # Check for duplicate image IDs
                    if image_id in uploaded_image_ids:
                        print(f"    🚨 WARNING: Image ID {image_id} was already returned for file {uploaded_image_ids[image_id]}!")
                        print(f"    🚨 Now being returned for file {image_filename}")
                    
                    uploaded_image_ids[image_id] = image_filename
                    print(f"    ✅ {image_color} uploaded with ID: {image_id} (file: {image_filename})")
                except Exception as e:
                    print(f"    ❌ Failed to upload {image_color}: {e}")
                    continue
            else:
                print(f"    🔄 {image_color} image already uploaded: {image_filename}")
                continue
            
            # Apply this image to all variants that use this image_color
            for variant in variants_for_color:
                variant_images[variant["id"]] = image_id
                available_variants[variant["id"]] = variant
                print(f"    ✨ Applied {image_color} image to {variant['color']} variant (ID: {variant['id']})")
        
        if not variant_images:
            raise Exception("No variant images could be mapped - check that image files exist for configured colors")
        
        print(f"    📊 Successfully mapped {len(processed_images)} images to {len(variant_images)} variants")
        
        # Convert available_variants dict back to list
        available_variants_list = list(available_variants.values())
        
        return variant_images, available_variants_list
    
    def make_product_request(self, product_data):
        """Make the API request to create the product"""
        response = requests.post(self.product_url, headers=self.headers, json=product_data)
        
        if response.status_code >= 200 and response.status_code < 300:
            try:
                response_data = response.json()
                result = {'success': True, 'message': 'Product created successfully!'}
                if 'id' in response_data:
                    result['product_id'] = response_data['id']
                return result
            except Exception as e:
                return {'success': True, 'message': 'Product created successfully!'}
        else:
            return {'success': False, 'message': f"Failed to create product. Server responded with: {response.text}"}


def main():
    parser = argparse.ArgumentParser(description='Create Printify products from folder of design files')
    parser.add_argument('--product', help='Product configuration to use (e.g., comfort_colors_1717)')
    parser.add_argument('--city', help='Process only this specific city (optional)')
    parser.add_argument('--list-configs', action='store_true', help='List available product configurations')
    parser.add_argument('--dry-run', action='store_true', help='Scan folder and show what would be created without uploading')
    parser.add_argument('--base-path', default='.', help='Base path where design folders are located (default: current directory)')
    
    args = parser.parse_args()
    
    # Check required arguments based on operation
    if not args.list_configs:
        if not args.product:
            parser.error("--product is required unless using --list-configs")
    
    print("🚀 Printify Product Uploader - Folder-Driven Version")
    print("=" * 60)
    
    # Initialize uploader
    try:
        uploader = FolderPrintifyUploader()
    except FileNotFoundError:
        print("❌ Configuration file 'product_config.json' not found!")
        return 1
    except Exception as e:
        print(f"❌ Error initializing uploader: {e}")
        return 1
    
    # List configurations if requested
    if args.list_configs:
        uploader.list_available_configs()
        return 0
    
    # Validate product configuration
    if args.product not in uploader.config["product_configs"]:
        print(f"❌ Product configuration '{args.product}' not found!")
        print("\nAvailable configurations:")
        uploader.list_available_configs()
        return 1
    
    # Show configuration details
    config_details = uploader.get_config_details(args.product)
    print(f"\n🎯 Using configuration: {config_details['name']}")
    print(f"   Blueprint ID: {config_details['blueprint_id']}")
    print(f"   Print Provider ID: {config_details['print_provider_id']}")
    print(f"   Variants: {config_details['variant_count']}")
    
    product_config = uploader.config["product_configs"][args.product]
    
    # Determine the folder to scan based on product configuration
    design_folder = product_config.get("design_folder", "")
    if design_folder:
        # Check if design_folder is an absolute path
        if os.path.isabs(design_folder):
            folder_path = design_folder
            print(f"   Design folder: {design_folder} (absolute path)")
        else:
            folder_path = os.path.join(args.base_path, design_folder)
            print(f"   Design folder: {design_folder} (relative to base)")
    else:
        folder_path = args.base_path
        print(f"   Design folder: (root)")
    
    print(f"   Scanning path: {folder_path}")
    
    # Validate folder path
    if not os.path.exists(folder_path):
        print(f"❌ Design folder not found: {folder_path}")
        if design_folder:
            print(f"   Make sure the '{design_folder}' folder exists in {args.base_path}")
        return 1
    
    # Scan folder for cities
    try:
        cities, city_files = uploader.scan_folder_for_cities(folder_path, product_config)
    except Exception as e:
        print(f"❌ Error scanning folder: {e}")
        return 1
    
    if not cities:
        print(f"❌ No cities found in folder {folder_path} matching pattern {product_config.get('file_pattern')}")
        return 1
    
    # Filter to specific city if requested
    if args.city:
        if args.city not in cities:
            print(f"❌ City '{args.city}' not found in folder. Available cities: {', '.join(cities)}")
            return 1
        cities = [args.city]
        print(f"\n🎯 Processing only city: {args.city}")
    
    # Dry run mode
    if args.dry_run:
        print(f"\n🔍 DRY RUN MODE - Showing what would be created:")
        for city in cities:
            print(f"\n📍 {city}:")
            available_colors = uploader.get_available_image_colors_for_city(folder_path, city, product_config)
            print(f"   Available colors: {', '.join(available_colors)}")
            
            possible_variants = []
            for variant in product_config["variants"]:
                if variant["image_color"] in available_colors:
                    possible_variants.append(f"{variant['color']} ({variant['size']})")
            
            print(f"   Would create {len(possible_variants)} variants: {', '.join(possible_variants)}")
        
        print(f"\n✅ Dry run complete. Would process {len(cities)} cities.")
        return 0
    
    # Process cities
    print(f"\n🔄 Processing {len(cities)} cities...")
    success_count = 0
    
    for i, city in enumerate(cities, 1):
        print(f"\n📦 City {i}/{len(cities)}: {city}")
        
        try:
            success, message = uploader.create_product_from_folder(folder_path, city, args.product)
            
            if success:
                success_count += 1
                print(f"  ✅ {message}")
            else:
                print(f"  ❌ {message}")
        
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    print(f"\n🎉 Completed! {success_count}/{len(cities)} products created successfully.")
    return 0 if success_count == len(cities) else 1


if __name__ == "__main__":
    sys.exit(main())