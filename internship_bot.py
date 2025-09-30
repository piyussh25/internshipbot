import os
import asyncio
import requests
from bs4 import BeautifulSoup
import telegram
from telegram import constants
import time
import schedule

# --- CONFIGURATION ---
WEBSITE_URL = "https://internshala.com/internships/"  # Internshala internships page
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # Get from environment variable
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")  # Get from environment variable
SEEN_INTERNSHIPS_FILE = "seen_internships.txt"
# -------------------

def get_seen_internships():
    """Reads the seen internships from the file."""
    try:
        with open(SEEN_INTERNSHIPS_FILE, "r") as f:
            return set(line.strip() for line in f)
    except FileNotFoundError:
        return set()

def save_seen_internship(internship_title):
    """Saves a new internship title to the file."""
    with open(SEEN_INTERNSHIPS_FILE, "a") as f:
        f.write(internship_title + "\n")

async def scrape_and_send_internships(url, seen_file, website_name):
    """Scrapes the specified website for new internships and sends them to the Telegram bot."""
    print(f"Checking for new internships on {website_name}...")
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, headers=headers)
        response.raise_for_status()  # Raise an exception for bad status codes
    except requests.exceptions.RequestException as e:
        print(f"Error fetching website {website_name}: {e}")
        return

    soup = BeautifulSoup(response.content, "html.parser")

    all_current_internships = []

    # Internshala scraping logic
    for internship_listing in soup.find_all("div", class_="individual_internship"):
        title_tag = internship_listing.find("h3", class_="job-internship-name")
        if title_tag:
            internship_title = title_tag.find("a", class_="job-title-href").text.strip()
            internship_link = "https://internshala.com" + title_tag.find("a", class_="job-title-href")["href"]
            all_current_internships.append({"title": internship_title, "link": internship_link})

    seen_internships = get_seen_internships()
    truly_new_internships = []
    available_but_not_yet_sent_internships = []

    for internship in all_current_internships:
        if internship["title"] not in seen_internships:
            truly_new_internships.append(internship)
            available_but_not_yet_sent_internships.append(internship)

    if truly_new_internships:
        print(f"Found {len(truly_new_internships)} truly new internships on {website_name}. Sending only the newest one.")
        internship_to_send = truly_new_internships[0]
        message = f"🔥 New Internship Alert! 🔥\n\n📌 Role: {internship_to_send['title']}\n🔗 Apply Here: {internship_to_send['link']}"
        await send_telegram_message(message)
        save_seen_internship(internship_to_send['title'])
    elif available_but_not_yet_sent_internships:
        print(f"No truly new internships found on {website_name}. Sending one previously unsent from current list.")
        # Send only the first available_but_not_yet_sent_internship
        internship_to_send = available_but_not_yet_sent_internships[0]
        message = f"📌 Internship Alert!\n\n📌 Role: {internship_to_send['title']}\n🔗 Apply Here: {internship_to_send['link']}"
        await send_telegram_message(message)
        save_seen_internship(internship_to_send['title'])
    else:
        print(f"No new internships found and no previously unsent internships on {website_name} in the current scrape.")

async def send_telegram_message(message):
    """Sends a message to the Telegram bot."""
    def escape_markdown_v2(text):
        # List of characters to escape in MarkdownV2
        # See https://core.telegram.org/bots/api#markdownv2-style
        escape_chars = '_*[]()~`>#+-=|{}.!'
        return ''.join(['\\' + char if char in escape_chars else char for char in text])

    try:
        bot = telegram.Bot(token=TELEGRAM_BOT_TOKEN)
        escaped_message = escape_markdown_v2(message)
        await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=escaped_message, parse_mode=constants.ParseMode.MARKDOWN_V2)
        print("Telegram message sent!")
    except Exception as e:
        print(f"Error sending Telegram message: {e}")

async def main():
    # Run the check once at the beginning
    await scrape_and_send_internships(WEBSITE_URL, SEEN_INTERNSHIPS_FILE, "Internshala")

    # Schedule the check to run every 20 seconds
    schedule.every(20).seconds.do(lambda: asyncio.create_task(scrape_and_send_internships(WEBSITE_URL, SEEN_INTERNSHIPS_FILE, "Internshala")))

    while True:
        schedule.run_pending()
        await asyncio.sleep(1)

if __name__ == "__main__":
    asyncio.run(main())