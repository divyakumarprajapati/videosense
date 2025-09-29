#!/usr/bin/env python3
"""
Simple script to check for the latest versions of packages
"""
import subprocess
import sys
import re

# Current packages from requirements.txt
PACKAGES = [
    ("fastapi", "0.104.1"),
    ("uvicorn", "0.24.0"),  
    ("python-multipart", "0.0.6"),
    ("torch", "2.8.0"),
    ("torchvision", "0.23.0"),
    ("pytorchvideo", "0.1.5"),
    ("ffmpeg-python", "0.2.0"),
    ("numpy", "2.2.1"),
    ("Pillow", "11.0.0"),
    ("python-dotenv", "1.0.0")
]

def get_package_info(package_name):
    """Get package info using pip show"""
    try:
        # First try pip index versions (newer pip)
        result = subprocess.run(
            [sys.executable, "-m", "pip", "index", "versions", package_name],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            # Extract latest version from output
            output = result.stdout
            # Look for the first version number after "Available versions:"
            match = re.search(r'Available versions: ([0-9]+\.[0-9]+(?:\.[0-9]+)?)', output)
            if match:
                return match.group(1)
        
        # Fallback: use pip search or manual check
        # Try pip show to at least verify package exists
        result = subprocess.run(
            [sys.executable, "-m", "pip", "show", package_name],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return "Check manually"
        
        return None
    except Exception as e:
        return None

print("Checking package versions...\n")
print("Note: Some packages may need manual checking on PyPI\n")

for package, current in PACKAGES:
    latest = get_package_info(package)
    if latest and latest != "Check manually":
        print(f"{package}: {current} → Latest: {latest}")
    else:
        print(f"{package}: {current} → (check https://pypi.org/project/{package}/)")

print("\n" + "="*60)
print("To check the latest versions manually, visit:")
print("="*60)
for package, _ in PACKAGES:
    print(f"https://pypi.org/project/{package}/")