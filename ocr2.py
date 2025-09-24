import re
import pytesseract
import numpy as np
import cv2
from rapidfuzz import process, fuzz
from PIL import Image

SI_UNITS = ["g", "kg", "ml", "l", "pcs"]

# Fields for fuzzy matching
FIELDS = [
    "MRP",
    "Net Quantity",
    "Country of Origin",
    "Month & Year",
    "Best Before",
    "Generic Name",
    "Product Title",
    "Manufacturer",
    "Importer",
    "Customer Care",
    "Phone",
    "Email",
    "Dimensions",
    "Size"
]

def fuzzy_field_match(line):
    # Find the closest match among FIELDS
    match, score, _ = process.extractOne(line, FIELDS, scorer=fuzz.partial_ratio)
    if score > 70:  # only accept if similarity is good enough
        return match
    return None

def run_ocr(img_path):

    # Read image with OpenCV
    img = cv2.imread(img_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Threshold to get black & white
    thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]
    
    # Optional denoising
    thresh = cv2.medianBlur(thresh, 3)
    
    pil_img = Image.fromarray(thresh)

    # Use Tesseract with config
    custom_config = r'--oem 3 --psm 6'
    tex = pytesseract.image_to_string(pil_img, config=custom_config, lang='eng')

    # Optional: remove barcode digits
    text = "\n".join([line for line in tex.splitlines() if not re.match(r'^\d{8,}$', line)])

    info = {}

    print("=== OCR OUTPUT START ===")
    print(text)
    print("=== OCR OUTPUT END ===")

    # Process line by line with fuzzy match
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        field = fuzzy_field_match(line)
        if not field:
            continue

        # Extract field values
        if field == "MRP":
            val = re.search(r'₹?([\d,.]+)', line)
            if val:
                info["MRP"] = val.group(1)
                info["MRP_valid"] = "inclusive of all taxes" in line.lower()
        elif field == "Net Quantity":
            val = re.search(r'([\d,.]+)\s*([a-zA-Z]+)', line)
            if val:
                qty_val, qty_unit = val.group(1), val.group(2).lower()
                info["NetQty"] = f"{qty_val} {qty_unit}"
                info["NetQty_valid"] = qty_unit in SI_UNITS
        elif field == "Country of Origin":
            after = line.split(":")[-1].strip()
            info["Country"] = after
        elif field == "Month & Year":
            after = line.split(":")[-1].strip()
            info["MonthYear"] = after
        elif field == "Best Before":
            after = line.split(":")[-1].strip()
            info["BestBefore"] = after
        elif field == "Generic Name":
            after = line.split(":")[-1].strip()
            info["GenericName"] = after
        elif field == "Product Title":
            after = line.split(":")[-1].strip()
            info["Title"] = after
        elif field == "Manufacturer":
            after = line.split(":")[-1].strip()
            info["Manufacturer"] = after
        elif field == "Importer":
            after = line.split(":")[-1].strip()
            info["Importer"] = after
        elif field == "Customer Care":
            after = line.split(":")[-1].strip()
            info["Customer"] = after
        elif field == "Phone":
            phone = re.search(r'(\+?\d{1,3}[-\s]?)?\d{10}', line)
            if phone: info["Phone"] = phone.group(0)
        elif field == "Email":
            email = re.search(r'[\w\.-]+@[\w\.-]+', line)
            if email: info["Email"] = email.group(0)
        elif field == "Dimensions":
            dim = re.search(r'(\d+\.?\d*\s*(cm|m))', line)
            if dim: info["Dimensions"] = dim.group(0)
        elif field == "Size":
            size = re.search(r'\b(Small|Medium|Large|XL|XXL|\d{1,2}\s*EU)\b', line)
            if size: info["Size"] = size.group(0)

    # Net Qty U/N
    net_un = re.search(r'Net\s*Quantity[:\s]*(\d+)\s*(U|N)', text, re.IGNORECASE)
    if net_un:
        info["QtyNumber"] = net_un.group(1)
        info["QtyUnit"] = net_un.group(2).upper()
    else:
        info["QtyNumber"] = None
        info["QtyUnit"] = None

    return info

def check_rules(info):
    print("\nChecking product details...\n")

    # Product title
    if info.get("Title"):
        parts = info["Title"].split()
        if len(parts) >= 3:
            print("Product Title format looks OK:", info["Title"])
        else:
            print("Product Title may be incomplete:", info["Title"])
    else:
        print("Product Title missing")

    # MRP
    if info.get("MRP"):
        if info.get("MRP_valid"):
            print("MRP valid:", info["MRP"], "with 'inclusive of all taxes'")
        else:
            print("MRP invalid:", info["MRP"], "but missing 'inclusive of all taxes'")
    else:
        print("MRP missing")

    # Net Quantity
    if info.get("NetQty"):
        if info.get("NetQty_valid"):
            print("Net Quantity found:", info["NetQty"], "(valid SI unit)")
        else:
            print("Net Quantity found:", info["NetQty"], "but not in SI unit")
    else:
        print("Net Quantity missing")

    # Manufacturer
    print("Manufacturer:", info.get("Manufacturer") if info.get("Manufacturer") else "Missing")

    # Customer care
    print("Customer Care Name/Address:", info.get("Customer") if info.get("Customer") else "Missing")
    print("Phone:", info.get("Phone") if info.get("Phone") else "Missing or invalid")
    print("Email:", info.get("Email") if info.get("Email") else "Missing or invalid")

    # Month & Year
    print("Month & Year of Manufacture/Packing/Import:", info.get("MonthYear") if info.get("MonthYear") else "Missing or invalid")

    # Best Before / Use By
    if info.get("BestBefore"):
        print("Best Before / Use By:", info["BestBefore"])
    else:
        print("Best Before / Use By missing or not required for this product")

    # Net Qty U/N
    if info.get("QtyNumber") and info.get("QtyUnit"):
        print("Net Quantity U/N:", info["QtyNumber"], info["QtyUnit"])
    else:
        print("Net Quantity U/N missing or invalid")

    # Dimensions
    if info.get("Dimensions"):
        print("Dimensions:", info["Dimensions"])
    elif info.get("Size"):
        print("Size:", info["Size"])
    else:
        print("Dimensions / Size missing or invalid")

    # Country of Origin & Importer
    if info.get("Country"):
        print("Country of Origin:", info["Country"])
        if info["Country"].lower() != "india":
            if info.get("Importer"):
                print("Importer details found:", info["Importer"])
            else:
                print("Importer missing for imported product")
        else:
            if info.get("Importer"):
                print("Importer present but product is domestic")
    else:
        print("Country of Origin missing")

    # Generic Name
    print("Generic Name:", info.get("GenericName") if info.get("GenericName") else "Missing")


img_file = input("Enter image file path: ")
data = run_ocr(img_file)
check_rules(data)
