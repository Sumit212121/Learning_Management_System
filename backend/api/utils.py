import os
import jwt
import razorpay
import cloudinary
import cloudinary.uploader
from datetime import datetime, timedelta, timezone
from django.core.mail import send_mail
from django.utils.html import strip_tags

# ==========================================
# 1. JWT Token Generator
# ==========================================
def gen_token(user_id):
    """
    Generates a JWT token signed with user_id, valid for 7 days.
    """
    jwt_secret = os.getenv("JWT_SECRET", "django-insecure-fallback-secret-key-12345")
    payload = {
        "userId": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(days=7)
    }
    token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    if isinstance(token, bytes):
        token = token.decode('utf-8')
    return token

# ==========================================
# 2. SMTP Mail Sender
# ==========================================
def send_otp_mail(to_email, otp):
    """
    Sends an OTP email for resetting passwords via Django's core mail module.
    """
    subject = "Reset Your Password"
    html_content = f"<p>Your OTP for Password Reset is <b>{otp}</b>. It expires in 5 minutes.</p>"
    plain_message = strip_tags(html_content)
    from_email = os.getenv("EMAIL")
    
    send_mail(
        subject,
        plain_message,
        from_email,
        [to_email],
        html_message=html_content,
        fail_silently=False
    )

# ==========================================
# 3. Cloudinary Upload
# ==========================================
def upload_on_cloudinary(file_path):
    """
    Uploads a local file to Cloudinary and unlinks the local file.
    """
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET")
    )
    try:
        if not file_path or not os.path.exists(file_path):
            return None
        
        response = cloudinary.uploader.upload(file_path, resource_type="auto")
        
        # Delete temporary file
        if os.path.exists(file_path):
            os.remove(file_path)
            
        return response.get("secure_url")
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        print(f"Cloudinary upload error: {e}")
        return None

def upload_file_field(uploaded_file):
    """
    Saves an uploaded file locally in standard media/public folder temporarily,
    uploads it to Cloudinary, and deletes local temp file.
    """
    # Create temp directory
    temp_dir = os.path.join(os.getcwd(), "public")
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
        
    temp_file_path = os.path.join(temp_dir, uploaded_file.name)
    with open(temp_file_path, "wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)
            
    return upload_on_cloudinary(temp_file_path)

# ==========================================
# 4. Razorpay Integration
# ==========================================
def get_razorpay_client():
    """
    Returns an initialized Razorpay Client.
    """
    key_id = os.getenv("RAZORPAY_KEY_ID", "add your razorpay key id")
    key_secret = os.getenv("RAZORPAY_SECRET", "add your razorpay secret")
    return razorpay.Client(auth=(key_id, key_secret))

# ==========================================
# 5. Gemini AI Keyword Resolver
# ==========================================
def get_gemini_keyword(input_query):
    """
    Queries Gemini AI to resolve search intent to a single category/level keyword.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "add your gemini api key":
        return "Others"
        
    prompt = f"""You are an intelligent assistant for an LMS platform. A user will type any query about what they want to learn. Your task is to understand the intent and return one **most relevant keyword** from the following list of course categories and levels:

- App Development  
- AI/ML  
- AI Tools  
- Data Science  
- Data Analytics  
- Ethical Hacking  
- UI UX Designing  
- Web Development  
- Others  
- Beginner  
- Intermediate  
- Advanced  

Only reply with one single keyword from the list above that best matches the query. Do not explain anything. No extra text.

Query: {input_query}
"""
    # We attempt to import from the new modern google-genai SDK first
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        return response.text.strip()
    except Exception as e1:
        print(f"Failed to use new google-genai SDK: {e1}. Trying legacy google-generativeai SDK...")
        # Fallback to legacy SDK if installed
        try:
            import google.generativeai as legacy_genai
            legacy_genai.configure(api_key=api_key)
            model = legacy_genai.GenerativeModel('gemini-1.5-flash')
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e2:
            print(f"Fallback to legacy SDK also failed: {e2}")
            # Absolute fallback based on simple regex keyword scanning if APIs fail
            categories = [
                "App Development", "AI/ML", "AI Tools", "Data Science", 
                "Data Analytics", "Ethical Hacking", "UI UX Designing", 
                "Web Development", "Beginner", "Intermediate", "Advanced"
            ]
            for cat in categories:
                if cat.lower() in input_query.lower():
                    return cat
            return "Others"
