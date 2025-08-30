import os
import requests
import psycopg2
from dotenv import load_dotenv

# Load environment variables from your .env file
load_dotenv()

# --- News API Configuration ---
# Fetches the API key from your .env file
NEWS_API_KEY = os.getenv("NEWS_API_KEY")
NEWS_API_URL = "https://newsapi.org/v2/top-headlines"

def get_db_connection():
    """Establishes and returns a connection to the PostgreSQL database."""
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT")
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"❌ Database connection failed: {e}")
        return None

def fetch_news_from_api():
    """
    Fetches the latest business news articles from the NewsAPI.org service.
    Returns a list of article dictionaries.
    """
    if not NEWS_API_KEY:
        print("❌ CRITICAL ERROR: NEWS_API_KEY is not set in the .env file.")
        print("Please get a free API key from newsapi.org and add it to your .env file.")
        return []

    # Parameters for the API request: top business headlines from the US
    params = {
        'category': 'business',
        'language': 'en',
        'country': 'us',
        'pageSize': 25,  # Fetch up to 25 articles
        'apiKey': NEWS_API_KEY
    }

    print("📰 Fetching latest business news from NewsAPI.org...")
    try:
        response = requests.get(NEWS_API_URL, params=params, timeout=10)
        # This will raise an exception for HTTP errors (like 401, 404, 500)
        response.raise_for_status()
        data = response.json()

        if data.get("status") == "ok":
            articles_found = []
            for item in data.get("articles", []):
                # We use the article's 'description' for better AI analysis,
                # falling back to the 'title' if the description is missing.
                content_to_analyze = item.get("description") or item.get("title")
                
                # Skip articles that have no content to analyze
                if not content_to_analyze or '[Removed]' in content_to_analyze:
                    continue

                articles_found.append({
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "source": item.get("source", {}).get("name"),
                    "content": content_to_analyze
                })
            
            print(f"✅ Successfully found {len(articles_found)} valid articles.")
            return articles_found
        else:
            # Handle API-specific errors (e.g., invalid key)
            print(f"❌ News API returned an error: {data.get('message')}")
            return []

    except requests.exceptions.RequestException as e:
        print(f"❌ Network error or failed request to News API: {e}")
        return []

def store_articles(articles):
    """
    Stores a list of articles into the PostgreSQL database.
    It intelligently avoids inserting duplicates based on the article URL.
    """
    conn = get_db_connection()
    if not conn:
        print("Skipping article storage due to database connection failure.")
        return

    inserted_count = 0
    with conn.cursor() as cursor:
        # This SQL query is robust: it inserts a new article only if the URL isn't already in the table.
        insert_query = """
        INSERT INTO articles (title, url, source, content)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (url) DO NOTHING;
        """
        for article in articles:
            # Ensure we don't try to insert records with missing essential data
            if article['title'] and article['url']:
                try:
                    cursor.execute(insert_query, (article['title'], article['url'], article['source'], article['content']))
                    # cursor.rowcount will be 1 if a row was inserted, 0 if it was skipped (due to conflict)
                    if cursor.rowcount > 0:
                        inserted_count += 1
                except psycopg2.Error as e:
                    print(f"❌ Database error for article '{article['title']}': {e}")
                    conn.rollback()  # Rollback the single failed transaction
    
    conn.commit()  # Commit all successful inserts
    conn.close()
    print(f"💾 Database update complete. Inserted {inserted_count} new articles.")

# This block allows the script to be run directly from the command line
if __name__ == "__main__":
    latest_articles = fetch_news_from_api()
    if latest_articles:
        store_articles(latest_articles)
    else:
        print("No new articles were fetched to store in the database.")