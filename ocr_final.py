import re
import pytesseract
import numpy as np
import cv2

SI_UNITS_F_C = ["g", "kg", "ml", "l"]
SI_UNITS_E=["u","n","pcs","unit"]

def check_ocr_report(img_path):

    # Read image with OpenCV
    img = cv2.imread(img_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Threshold to get black & white
    thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]
    # denoising
    thresh = cv2.medianBlur(thresh, 3)
    # Convert to PIL for pytesseract
    from PIL import Image
    pil_img = Image.fromarray(thresh)

    # Use Tesseract with config
    custom_config = r'--oem 3 --psm 6'
    tex = pytesseract.image_to_string(pil_img, config=custom_config, lang='eng')
    # remove barcode digits
    text = "\n".join([line for line in tex.splitlines() if not re.match(r'^\d{8,}$', line)])
    report = {}

    # MRP
    if "mrp" in text.lower():
        if "inclusive of all taxes" not in text.lower() and "inc. of all taxes" not in text.lower():
            report["MRP"]= "MRP is present but Invalid format. Should include 'inclusive of all taxes' or 'incl. of all taxes'"
    else:
        report["MRP"]= "MRP missing"
    
    #category
    if any(word in text.lower() for word in ["cream", "lipstick", "lotion", "shampoo", "perfume" ,"chanel","conditioner", "soap", "facewash", "moisturizer"]):
        cat="cosmetics"
    elif any(word in text.lower() for word in ["juice", "pepsi","nut","soda", "chips", "oil", "nut", "snack", "candy", "chocolate", "biscuit", "bread", "milk", "yogurt", "fortune", "cheese"]):
        cat="food"
    elif any(word in text.lower() for word in ["headphone","hp", "charger", "cable", "adapter", "laptop", "electronics","mobile", "tablet"]):
        cat="electronics"

    # Net Quantity
    qty = re.search(r'Net\s*(?:Quantity|Qty)[:\.\s]*([\d,.]+)\s*([a-zA-Z]+)', text, re.IGNORECASE)
    if qty:
        qty_val = qty.group(1)
        qty_unit = qty.group(2).lower()
        if "," in qty_val:
            if cat=="food"or cat=="cosmetics":
                if qty_unit not in SI_UNITS_F_C:
                    report["NetQty"]=f"There should not be a comma in net quantity value. Also, Net Quantity unit '{qty_unit}' is not a valid SI unit for food/cosmetics. It should be one of {', '.join(SI_UNITS_F_C)}"
            else:
                if qty_unit not in SI_UNITS_E:
                    report["NetQty"]=f"There should not be a comma in net quantity value. ALso, Net Quantity unit '{qty_unit}' is not a valid SI unit for electronics. It should be one of {', '.join(SI_UNITS_E)}"
        else:
            if cat=="food"or cat=="cosmetics":
                if qty_unit not in SI_UNITS_F_C:
                    report["NetQty"]=f"Net Quantity unit '{qty_unit}' is not a valid SI unit for food/cosmetics. It should be one of {', '.join(SI_UNITS_F_C)}"
            else:
                if qty_unit not in SI_UNITS_E:
                    report["NetQty"]=f"Net Quantity unit '{qty_unit}' is not a valid SI unit for electronics. It should be one of {', '.join(SI_UNITS_E)}"
    else:
        report["NetQty"]="Net Quantity missing"

    
    #CustomerCare
    if not any(word in text.lower() for word in ["customer care", "email", "support"]):
        report["CustomerCare_email"] = "Customer Care email address details missing"
    pattern = r"\b\d{10}\b|\b1800-\d{3}-\d{4}\b|\b1800-\d{3}-\d{3}\b"
    phone = re.findall(pattern, text)
    if phone==[]:
        report["CustomerCare_phone"] = "Customer Care phone number details missing"
    

    # Month&Year Manufacture /Pack /Import
    if not any(word in text.lower() for word in ["mfg" , "mfd" , "month & year", "mfgd" , "mfg date" , "mfd date" , "mfg dt" , "Mfd Dt" , "manufacture date" , "manufactured on" , "date of manufacture"]):
        report["Manufacture date"] = "Month & Year of Manufacture missing"

    # BestBefore /UseBy
    if cat=="food"or cat=="cosmetics":
        if not any(word in text.lower() for word in ["best before", "use by", "expiry date", "exp date", "best before date"]):
            report["BestBefore"] = "Best Before / Use By details missing in this product as it belongs to food/cosmetics category"

    # Generic name
    #if("generic name" not in text.lower()):
        #report["GenericName"] = "Generic Name missing"

    #Manufacturer Name & Address
    if not any(word in text.lower() for word in ["manufacturer", "mfg by", "mfd by", "manufactured by", "mfgd by", "mfgd on", "mfd on", "manufactured on"]):
        report["Manufacturer"] = "Manufacturer Name & Address missing"
    
    # Country of Origin
    if("country of origin" not in text.lower()):
        report["Country"] = "Country of Origin missing"
    
    # Importer details
    country = re.search(r'Country of Origin[:\s]*(.*)', text, re.IGNORECASE)
    if "india" not in country.group(1).lower():
        if not any(word in text.lower() for word in ["importer", "imported by", "imported & marketed by"]):
            report["Importer"] = "Importer details missing for imported product"
    if report=={}:
        report["Status"]="Product Label is Valid. All details are present"
    return report


def check_rules(info):

    report={}
# MRP
    if "mrp" in info["mrp"].lower:
        if "inclusive of all taxes" not in info["mrp"].lower() and "incl. of all taxes" not in info["mrp"].lower():
            report["MRP"]= "MRP is present but Invalid format. Should include 'inclusive of all taxes' or 'incl. of all taxes'"
    else:
        report["MRP"]= "MRP missing"
    

    # Net Quantity
    if info["net_quantity"]:
        if info["category"]=="food"or info["category"]=="cosmetics":
            for qty_unit in SI_UNITS_F_C:
                if qty_unit not in info["net_quantity"].lower():
                    report["NetQty"]=f"Net Quantity unit '{qty_unit}' is not a valid SI unit for food/cosmetics. It should be one of {', '.join(SI_UNITS_F_C)}"
                    break
        else:
            for qty_unit in SI_UNITS_E:
                if qty_unit not in info["net_quantity"].lower():
                    report["NetQty"]=f"Net Quantity unit '{qty_unit}' is not a valid SI unit for electronics. It should be one of {', '.join(SI_UNITS_E)}"
                    break
    else:
        report["NetQty"]="Net Quantity missing"

    
    #CustomerCare
    if info["customer_care_email"]==None:
        report["CustomerCare_email"] = "Customer Care email address details missing"
    if info["customer_care_phone"]==None:
        report["CustomerCare_phone"] = "Customer Care phone number details missing"
    

    # Month&Year Manufacture /Pack /Import
    if info["month_year"]==None:
        report["Manufacture date"] = "Month & Year of Manufacture missing"

    # BestBefore /UseBy
    if info["category"]=="food" or info["category"]=="cosmetics":
        if info["best_before"]==None:
            report["BestBefore"] = "Best Before / Use By details missing in this product as it belongs to food/cosmetics category"

    # Generic name
    if info["generic_name"]==None:
        report["GenericName"] = "Generic Name missing"

    #Manufacturer Name & Address
    if info["manufacturer"]==None:
        report["Manufacturer"] = "Manufacturer Name & Address missing"
    
    # Country of Origin
    if info["country"]==None:
        report["Country"] = "Country of Origin missing"
    
    # Importer details
    if info["country"] and "india" not in info["country"].lower():
        if info["importer"]==None:
            report["Importer"] = "Importer details missing for imported product"
    
    #all valid case
    if report=={}:
        report["Status"]="Product Label is Valid. All details are present"

    return report

img_file = input("Enter image file path: ")
report = check_ocr_report(img_file)
print("\n".join([f"{k}: {v}" for k, v in report.items()]))