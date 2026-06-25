from google import genai
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize the Gemini client
# Note: Removed the debug print for security
client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

def generate_ai_response(question, country, sector, language="English"):
    """
    Generates a generic AI response using Gemini 2.5 Flash.
    """
    prompt = f"""

You are a financial regulatory compliance expert.

Answer the following question in {language} language.

If the response is generated in English internally,
translate it fully into {language} before returning.

Question:
{question}

Country: {country}
Sector: {sector}
"""


    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        
        # Ensure we actually got text back
        if response and response.text:
            return response.text.strip()
        else:
            return "I apologize, but I could not generate a response at this time."

    except Exception as e:
        print(f"LLM Service Error: {e}")
        return "I am currently experiencing technical difficulties connecting to the AI service. Please try again later."