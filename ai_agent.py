import os
import io
import json
from google import genai
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-pro"]

def generate_with_fallback(contents):
    last_error = None
    for model_name in MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents
            )
            return response.text
        except Exception as e:
            last_error = e
            continue
    raise last_error

def analyze_receipt(image_bytes: bytes):
    image = Image.open(io.BytesIO(image_bytes))
    prompt = """
    You are VeloStaff AI Accountant. Analyze this receipt or bank statement image carefully.
    Rules:
    - If it is a bank statement, check Debit vs Credit columns carefully:
      - Money going OUT (Debit / Withdrawal / Payment) MUST have category "Expense".
      - Money coming IN (Credit / Deposit / Sales) MUST have category "Sales".
    - Ignore zero-amount (0.00) entries.
    - Extract the exact date for each row if available.
    Return ONLY raw JSON (no markdown, no ```json tags) in this exact structure:
    {
      "currency": "ETB",
      "items": [
        {"date": "YYYY-MM-DD", "name": "Description", "category": "Sales or Expense", "price": 100.0}
      ]
    }
    """
    raw_text = generate_with_fallback((prompt, image)).strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()
    return json.loads(raw_text)

def customer_support_reply(customer_message: str, business_info: str):
    prompt = f"""
    You are VeloStaff, a polite and professional AI sales assistant for this business:
    {business_info}
    
    Reply to the customer's message clearly and helpfully to close the sale:
    Customer: {customer_message}
    """
    return generate_with_fallback(prompt)
