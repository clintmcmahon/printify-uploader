# Quick Setup Instructions

## 1. Clone Repository
```bash
git clone <your-repo-url>
cd printify-uploader
```

## 2. Install Dependencies
```bash
pip install -r requirements.txt
```

## 3. Setup API Credentials
```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your credentials
# Get your credentials from: https://printify.com/app/account/api
```

## 4. Test Setup
```bash
python run_folder_uploader.py --list-configs
```

## 5. Ready to Use!
```bash
# Create products for all cities
python run_folder_uploader.py --product comfort_colors_1717

# Create products for specific city
python run_folder_uploader.py --product lane_seven_LS14004 --city Atlanta

# Preview without creating (dry run)
python run_folder_uploader.py --product comfort_colors_1717 --dry-run
```

For detailed documentation, see [README.md](README.md)