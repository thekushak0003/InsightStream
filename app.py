from flask import Flask, jsonify
from flask_cors import CORS
import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()
app = Flask(__name__)
# CORS is essential for allowing the frontend (on a different port) to communicate with this backend
CORS(app)

def get_db_connection():
    """Establishes and returns a new connection to the database."""
    conn = psycopg2.connect(
        dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
    )
    return conn

@app.route("/api/articles")
def get_articles():
    """
    API endpoint to fetch the list of processed articles for the main display.
    """
    try:
        conn = get_db_connection()
        # Using DictCursor allows accessing columns by name (e.g., row['title'])
        cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cursor.execute(
            "SELECT id, title, url, source, sentiment, summary, published_at "
            "FROM articles WHERE sentiment IS NOT NULL AND summary IS NOT NULL "
            "ORDER BY published_at DESC LIMIT 30;"
        )
        articles = [dict(row) for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        return jsonify(articles)
    except Exception as e:
        print(f"❌ API Error in /api/articles: {e}")
        return jsonify({"error": "Could not retrieve articles"}), 500

# --- NEW FEATURE: Analytics Endpoint ---
@app.route("/api/analytics_summary")
def get_analytics_summary():
    """
    This new endpoint performs data aggregation on the server to provide high-level insights
    for the analytics dashboard. This is a core "data science" function.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

        # Query 1: Calculate the distribution of sentiments (e.g., {POSITIVE: 10, NEGATIVE: 5})
        sentiment_query = """
        SELECT sentiment, COUNT(id) as count
        FROM articles
        WHERE sentiment IS NOT NULL
        GROUP BY sentiment;
        """
        cursor.execute(sentiment_query)
        sentiment_data = {row['sentiment']: row['count'] for row in cursor.fetchall()}

        # Query 2: Calculate the number of articles from each source (e.g., {Reuters: 15, CNBC: 5})
        source_query = """
        SELECT source, COUNT(id) as count
        FROM articles
        WHERE source IS NOT NULL AND source != ''
        GROUP BY source
        ORDER BY count DESC;
        """
        cursor.execute(source_query)
        source_data = {row['source']: row['count'] for row in cursor.fetchall()}

        cursor.close()
        conn.close()

        # Combine the results into a single JSON response
        return jsonify({
            "sentiment_distribution": sentiment_data,
            "source_distribution": source_data
        })
    except Exception as e:
        print(f"❌ API Error in /api/analytics_summary: {e}")
        return jsonify({"error": "Could not retrieve analytics data"}), 500


if __name__ == "__main__":
    # This starts the Flask web server
    app.run(debug=True, port=5001)