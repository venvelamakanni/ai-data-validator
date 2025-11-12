"""
Example Script: How to use the 'ai-data-validator' library (v0.2.0)

This script shows a developer how to use our expanded package
to validate data and get a detailed PII report.

It demonstrates:
1. Basic validation and reporting.
2. Advanced custom redaction (e.g., masking).
3. How schema validation failures are caught.
"""
from pydantic import BaseModel, EmailStr
from pydantic.errors import ValidationError
from typing import List

# We import the main function AND our new helper objects
try:
    from ai_data_validator import validate_and_clean
    from ai_data_validator.report import ValidationReport
    from presidio_anonymizer.entities import OperatorConfig
except ImportError:
    print("Error: Could not import 'ai-data-validator'.")
    print("Please install it first by running 'pip install -e .' \n")
    exit(1)
except Exception as e:
    print(f"Error initializing library: {e}")
    print("This may be due to the spaCy model. Run:")
    print("python -m spacy download en_core_web_lg")
    exit(1)


# --- 1. Define a COMPLEX Pydantic Schema ---
# A developer can define any schema, including nested
# models and lists of models.
class Address(BaseModel):
    street: str
    city: str
    zip_code: str

class UserProfile(BaseModel):
    user_id: int
    full_name: str
    email: EmailStr
    shipping_address: Address
    past_comments: List[str]

# --- 2. Define "Dirty" Input Data ---
# This is the raw JSON/dict from an API request.
# It has PII in the top level, in a nested object,
# and in a list of strings!
dirty_data = {
    "user_id": 12345,
    "full_name": "Jane Doe",
    "email": "jane.doe@personal.com",
    "shipping_address": {
        "street": "123 Main St",
        "city": "New York",
        "zip_code": "10001"
    },
    "past_comments": [
        "First comment, all good.",
        "Second comment, my phone is (555) 987-6543",
        "Third comment, my name is also Jane Doe." # Note: 2x PERSON
    ]
}

print("="*50)
print("--- TEST 1: Default Validation & Redaction ---")
print("="*50)

print(f"\n[1.1] DIRTY DATA (Original):\n{dirty_data}\n")

try:
    # --- 3. Run the Validator (Default) ---
    report = validate_and_clean(
        data=dirty_data,
        model=UserProfile
        # No 'custom_operators' provided, so it uses the default
    )
    
    print("[1.2] VALIDATION REPORT (The Return Object):")
    print(f"  - PII Types Found: {report.pii_types_found}")
    print(f"  - Total Redactions: {report.pii_redaction_count}")
    
    print("\n[1.3] CLEAN MODEL (Safe to Use):")
    print(report.clean_model.json(indent=2))
    
    print("\nSUCCESS: Data was validated and PII was recursively redacted.")

except ValidationError as e:
    print(f"--- FAILED: Data Validation Error ---\n{e}\n")


print("\n" + "="*50)
print("--- TEST 2: Custom Redaction (Masking) ---")
print("="*50)

# --- 4. Define a Custom Redaction Strategy ---
# This is the "expanded scope" feature.
# We want to replace PERSON with a generic tag,
# but *mask* phone numbers like a bank would.
custom_strategy = {
    "PERSON": OperatorConfig("replace", {"new_value": "[USER]"}),
    "PHONE_NUMBER": OperatorConfig(
        "mask", 
        {
            "type": "mask",
            "masking_char": "*", 
            "chars_to_mask": 7, 
            "from_end": True
        }
    ),
    # Any types not listed here (like LOCATION) will
    # use the "DEFAULT" operator: [REDACTED]
}

print(f"\n[2.1] Using custom strategy: Masking phone numbers...")

try:
    # --- 5. Run the Validator (Custom) ---
    custom_report = validate_and_clean(
        data=dirty_data,
        model=UserProfile,
        custom_operators=custom_strategy # <-- We pass our strategy here
    )
    
    print("\n[2.2] VALIDATION REPORT (Custom):")
    print(f"  - PII Types Found: {custom_report.pii_types_found}")
    print(f"  - Total Redactions: {custom_report.pii_redaction_count}")
    
    print("\n[2.3] CLEAN MODEL (Custom Redacted):")
    print(custom_report.clean_model.json(indent=2))
    
    print("\nSUCCESS: Note 'full_name' is [USER] and 'past_comments' has")
    print("         a masked phone number '(***) ***-6543' and [USER].")

except ValidationError as e:
    print(f"--- FAILED: Data Validation Error ---\n{e}\n")

# --- 6. Test a Validation Failure ---
print("\n" + "="*50)
print("--- TEST 3: Schema Validation Failure ---")
print("="*50)

invalid_data = {
    "user_id": 999,
    "full_name": "Test User",
    "email": "not-an-email", # This should fail Pydantic validation
    "shipping_address": {
        "street": "123 Fake St",
        "city": "Fakeville",
        "zip_code": "ABCDE" # This is fine
    },
    "past_comments": ["This data is bad."]
}

print(f"\n[3.1] INVALID DATA:\n{invalid_data}\n")

try:
    validate_and_clean(data=invalid_data, model=UserProfile)
except ValidationError as e:
    print(f"[3.2] CAUGHT VALIDATION ERROR (as expected):")
    print(e)
    print("\nSUCCESS: Pydantic correctly blocked the invalid data.")