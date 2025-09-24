import re
import pytesseract
import numpy as np
import cv2

SI_UNITS = ["g", "kg", "ml", "l", "pcs"]

def run_ocr(img_path):

    # Read image with OpenCV
    img = cv2.imread(img_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Threshold to get black & white
    thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]
    
    # Optional denoising
    thresh = cv2.medianBlur(thresh, 3)
    
    # Convert to PIL for pytesseract
    from PIL import Image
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

    # MRP
    mrp= re.search(r'(?:MRP[:\s]*)?(?:Rs\.?|₹|%|$|@|#)\s*([\d]+(?:[\.,]\d{1,2})?)', text, re.IGNORECASE)
    if mrp:
        info["MRP"] = mrp.group(1)
        if "inclusive of all taxes" in text.lower():
            info["MRP_valid"] = True
        else:
            info["MRP_valid"] = False
    else:
        info["MRP"] = None

    # Net Quantity
    qty = re.search(r'Net\s*(?:Quantity|Qty)[:\.\s]*([\d,.]+)\s*([a-zA-Z]+)', text, re.IGNORECASE)
    if qty:
        qty_val = qty.group(1)
        qty_unit = qty.group(2).lower()
        info["NetQty"] = f"{qty_val} {qty_unit}"
        info["NetQty_valid"] = qty_unit in SI_UNITS
    else:
        info["NetQty"] = None
        info["NetQty_valid"] = False

    # Net Qty U/N
    net_un = re.search(r'Net\s*Quantity|Qty[:\s]*(\d+)\s*(U|N)', text, re.IGNORECASE)
    if net_un:
        info["QtyNumber"] = net_un.group(1)
        if(net_un.group(2)):
            info["QtyUnit"] = net_un.group(2).upper()
    else:
        info["QtyNumber"] = None
        info["QtyUnit"] = None
    
    #CustomerCare
    cc = re.search(r'(Customer\s*Care|Contact)[:\s]*(.*)', text, re.IGNORECASE)
    info["Customer"] = cc.group(2).strip() if cc else None
    phone = re.search(r'(\+?\d{1,3}[-\s]?)?\d{10}', text)
    info["Phone"] = phone.group(0) if phone else None
    email = re.search(r'[\w\.-]+@[\w\.-]+', text)
    info["Email"] = email.group(0) if email else None

    # Month&Year Manufacture /Pack /Import
    my = re.search(r'((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{4})|(\d{1,2}[-/]\d{4})', text, re.IGNORECASE)
    info["MonthYear"] = my.group(0) if my else None

    # BestBefore /UseBy
    bb = re.search(r'(Best\s*before|Use\s*by)[:\s]*([\d]{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{4}|\d+\s*(?:months|years)\s*from\s*manufacture)',text, re.IGNORECASE)
    info["BestBefore"] = bb.group(2).strip() if bb else None

    # Dimensions / Size
    dim = re.search(r'(?:Dimensions|Size)[:\s]*([\d\.]+\s*(?:x\s*[\d\.]+\s*)?(cm|m))', text, re.IGNORECASE)
    info["Dimensions"] = dim.group(1) if dim else None


    # Generic name
    gen = re.search(r'(Generic\s*Name|Product)[:\s]*(.*)', text, re.IGNORECASE)
    info["GenericName"] = gen.group(2).strip() if gen else None

    #Product title
    title = re.search(r'Product Title[:\s]*(.*)', text, re.IGNORECASE)
    info["Title"] = title.group(1).strip() if title else None
    
    # Country of Origin
    country = re.search(r'Country of Origin[:\s]*(.*)', text, re.IGNORECASE)
    info["Country"] = country.group(1).strip() if country else None

    # Manufacturer, Packer, Importer (multi-line)
    def extract_multiline_field(text, field_names):
        lines = text.splitlines()
        capture = False
        result = []
        field_regex = r'|'.join([fr"{name}\b[:\s]*" for name in field_names])
        all_fields_regex = r'(Customer|MRP|Net Quantity|Country|Best Before|Generic Name|Product Title|Dimensions|Size|Packer|Importer|Manufacturer)'

        for line in lines:
            line_clean = line.strip()
            if not line_clean:
                continue
            if re.search(field_regex, line_clean, re.IGNORECASE):
                capture = True
                after_label = re.split(field_regex, line_clean, flags=re.IGNORECASE)[-1].strip()
                if after_label:
                    result.append(after_label)
                continue
            if capture and re.search(all_fields_regex, line_clean, re.IGNORECASE):
                capture = False
            if capture:
                result.append(line_clean)

        return " ".join(result) if result else None
    
    info["Manufacturer"] = extract_multiline_field(text, ["Manufacturer","Manufactured by"])
    info["Packer"]       = extract_multiline_field(text, ["Packer"])
    info["Importer"]     = extract_multiline_field(text, ["Importer"])
    for field in ["Manufacturer", "Packer", "Importer"]:
        val = info.get(field)
        if val:
            pincode = re.search(r'\b\d{6}\b', val)
            info[f"{field}_pincode"] = pincode.group(0) if pincode else None
        else:
            info[f"{field}_pincode"] = None

    return info


def check_rules(info):
    print("\nChecking product details...\n")

#Product title
    if info["Title"]:
        parts = info["Title"].split()
        if len(parts) >= 3:
            print("Product Title format looks OK:", info["Title"])
        else:
            print("Product Title may be incomplete:", info["Title"])
    else:
        print("Product Title missing")

    # MRP
    if info["MRP"]:
        if info.get("MRP_valid"):
            print("MRP valid:", info["MRP"], "with 'inclusive of all taxes'")
        else:
            print("MRP invalid:", info["MRP"], "but missing 'inclusive of all taxes'")
    else:
        print("MRP missing")

    # Net Quantity
    if info["NetQty"]:
        if info["NetQty_valid"]:
            print("Net Quantity found:", info["NetQty"], "(valid SI unit)")
        else:
            print("Net Quantity found:", info["NetQty"], "but not in SI unit")
    else:
        print("Net Quantity missing")

    # Manufacturer
    if info["Manufacturer"]:
        print("Manufacturer:", info["Manufacturer"])
    else:
        print("Manufacturer not found")
    
    
    # Customer care
    print("Customer Care Name/Address:", info["Customer"] if info["Customer"] else "Missing")
    print("Phone:", info["Phone"] if info["Phone"] else "Missing or invalid")
    print("Email:", info["Email"] if info["Email"] else "Missing or invalid")

    # Month & Year
    print("Month & Year of Manufacture/Packing/Import:", info["MonthYear"] if info["MonthYear"] else "Missing or invalid")

    # Best Before / Use By
    if info["BestBefore"]:
        print("Best Before / Use By:", info["BestBefore"])
    else:
        print("Best Before / Use By missing or not required for this product")

    # Net Qty U/N
    if info["QtyNumber"] and info["QtyUnit"]:
        print("Net Quantity U/N:", info["QtyNumber"], info["QtyUnit"])
    else:
        print("Net Quantity U/N missing or invalid")

    # Dimensions
    if info["Dimensions"]:
        print("Dimensions:", info["Dimensions"])
    else:
        print("Dimensions missing ")

    # Country of Origin & Importer
    if info["Country"]:
        print("Country of Origin:", info["Country"])
        if "india" not in info["Country"].lower():
            if info.get("Importer"):
                print("Importer details found:", info["Importer"])
            else:
                print("Importer missing for imported product")
        else:
            if info.get("Importer"):
                print("Importer present but product is domestic")
    else:
        print("Country of Origin missing")

    # Manufacturer / Packer / Importer pincode checker
    for field in ["Manufacturer", "Packer", "Importer"]:
        val = info.get(field)
        pincode = info.get(f"{field}_pincode")
        if val:
            if pincode:
                print(f"{field} pincode present: {pincode}")
            else:
                print(f"{field} pincode missing!")

    # Generic Name
    print("Generic Name:", info["GenericName"] if info["GenericName"] else "Missing")

img_file = input("Enter image file path: ")
data = run_ocr(img_file)
check_rules(data)