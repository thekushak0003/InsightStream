import os
import requests
import json
import psycopg2
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-1.5-flash-latest"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent?key={GEMINI_API_KEY}"

def get_db_connection():
    try:
        conn = psycopg2.connect(dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"))
        return conn
    except psycopg2.OperationalError as e:
        print(f"❌ Database connection failed: {e}")
        return None

def analyze_with_gemini(text, task):
    if not GEMINI_API_KEY: raise ValueError("GEMINI_API_KEY is not set.")
    prompt = f"Analyze the sentiment of the following financial news headline. Respond with only one word: POSITIVE, NEGATIVE, or NEUTRAL.\n\nHeadline: \"{text}\"" if task == 'sentiment' else f"Summarize this financial news headline in one short, engaging sentence.\n\nHeadline: \"{text}\""
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    headers = {'Content-Type': 'application/json'}
    try:
        response = requests.post(API_URL, headers=headers, data=json.dumps(payload), timeout=15)
        response.raise_for_status()
        result = response.json()
        return result['candidates'][0]['content']['parts'][0]['text'].strip()
    except requests.exceptions.RequestException as e:
        print(f"❌ API request failed: {e}")
        return None
    except (KeyError, IndexError) as e:
        print(f"❌ Error parsing Gemini response: {e}")
        return None

def process_articles():
    conn = get_db_connection()
    if not conn: return
    updated_count = 0
    with conn.cursor() as cursor:
        cursor.execute("SELECT id, content FROM articles WHERE sentiment IS NULL;")
        articles_to_process = cursor.fetchall()
        print(f"🤖 Found {len(articles_to_process)} articles to analyze with Gemini.")
        for article_id, content in articles_to_process:
            print(f"Processing article ID: {article_id}...")
            sentiment = analyze_with_gemini(content, 'sentiment')
            summary = analyze_with_gemini(content, 'summary')
            if sentiment and summary:
                try:
                    cursor.execute("UPDATE articles SET sentiment = %s, summary = %s WHERE id = %s;", (sentiment, summary, article_id))
                    updated_count += 1
                except psycopg2.Error as e:
                    print(f"❌ Error updating article {article_id}: {e}")
                    conn.rollback()
    conn.commit()
    conn.close()
    print(f"✅ AI analysis complete. Updated {updated_count} articles.")

if __name__ == "__main__":
    process_articles()