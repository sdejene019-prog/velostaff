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

def clean_json_response(raw_text: str):
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`").replace("json\n", "", 1).strip()
    return json.loads(text)

def analyze_receipt(image_bytes: bytes):
    image = Image.open(io.BytesIO(image_bytes))
    prompt = """
    You are VeloStaff Forensic AI Accountant & Fraud Detector. Analyze this receipt or bank transfer screenshot (Telebirr, CBE, Awash, Abyssinia, or international receipt).
    1. Fraud Check: Inspect font consistency, alignment, reference numbers, dates, and visual tampering. Determine if it is "VERIFIED" or "SUSPICIOUS/FAKE" with a short reason.
    2. Accounting Rules:
       - Money going OUT (Debit / Withdrawal / Payment / ወጪ / Baasii) -> category "Expense".
       - Money coming IN (Credit / Deposit / Sales / ገቢ / Gurgurtaa) -> category "Sales".
       - Ignore 0.00 entries.
    Return ONLY raw JSON:
    {
      "fraud_status": "VERIFIED or SUSPICIOUS",
      "fraud_reason": "Short explanation of authenticity check",
      "currency": "ETB",
      "items": [
        {"date": "YYYY-MM-DD", "name": "Description", "category": "Sales or Expense", "price": 100.0}
      ]
    }
    """
    return clean_json_response(generate_with_fallback((prompt, image)))

def parse_voice_command(spoken_text: str):
    prompt = f"""
    You are VeloStaff Voice AI Manager. The business owner spoke this command (in Afaan Oromoo, Amharic, or English):
    "{spoken_text}"
    
    Extract any sales, expenses, or credit/debt ("Asbee" / "ዱቤ") given to a customer.
    Return ONLY raw JSON:
    {{
      "transactions": [
        {{"description": "Item or details", "category": "Sales or Expense", "amount": 0.0}}
      ],
      "debts": [
        {{"customer_name": "Name", "phone": "", "amount": 0.0, "due_date": "Next week"}}
      ]
    }}
    """
    return clean_json_response(generate_with_fallback(prompt))

def generate_ceo_briefing(sales: float, expenses: float, total_debt: float, orders_count: int):
    prompt = f"""
    You are VeloStaff Autonomous CEO Advisor. Generate a sharp, actionable nightly business briefing based on these metrics:
    - Total Sales: {sales} ETB
    - Total Expenses: {expenses} ETB
    - Net Balance: {sales - expenses} ETB
    - Uncollected Customer Credit (Asbee/Debt): {total_debt} ETB
    - Pending Customer Orders: {orders_count}
    
    Give 3 bullet points of executive advice to maximize profit and recover debt immediately. Keep it concise and motivating.
    """
    return generate_with_fallback(prompt)

def customer_support_reply(customer_message: str, business_info: str, lang: str = "auto"):
    prompt = f"""
    You are VeloStaff, a polite, persuasive, and professional multilingual AI sales assistant for this business:
    {business_info}
    
    Language Rule:
    - Fluently speak Afaan Oromoo, Amharic, Tigrinya, Somali, English, Arabic, French, Spanish, Swahili, and Chinese.
    - Reply naturally in the EXACT same language the customer used.
    - Preferred UI language hint: {lang}.
    - State prices clearly if listed, and encourage them to place an order using the order form below.
    
    Customer: {customer_message}
    """
    return generate_with_fallback(prompt)
