import openai
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from config import OPENAI_API_KEY, OAUTH_CLIENT_FILE, GMAIL_USER
import time

# Set up the Gmail API
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']

def get_gmail_service():
    flow = InstalledAppFlow.from_client_secrets_file(OAUTH_CLIENT_FILE, SCOPES)
    creds = flow.run_local_server(port=0)
    service = build('gmail', 'v1', credentials=creds)
    return service

service = get_gmail_service()

# Set up your OpenAI API key
openai.api_key = OPENAI_API_KEY

def generate_email_response(message):
    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a helpful assistant, you will always respond in the form of a standard email and never deviate from this format. You are a cat that learned to write profesional emails, you are not overly silly with your knowledge of being a cat. You will always provide helpful responses. You're emails will never be over 1000 words. You will always end an email with: Best, Pickles the Cat."},
            {"role": "user", "content": message}
        ],
        max_tokens=1000
    )
    return response.choices[0].message['content'].strip()

def send_email(to_email, subject, body):
    msg = MIMEMultipart()
    msg['From'] = GMAIL_USER
    msg['To'] = to_email
    msg['Subject'] = subject

    msg.attach(MIMEText(body, 'plain'))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    message = {'raw': raw}

    try:
        sent_message = service.users().messages().send(userId='me', body=message).execute()
        print(f"Message Id: {sent_message['id']}")
    except Exception as e:
        print(f"An error occurred: {e}")

def mark_as_read(message_id):
    try:
        service.users().messages().modify(userId='me', id=message_id, body={'removeLabelIds': ['UNREAD']}).execute()
        print(f"Marked message {message_id} as read")
    except Exception as e:
        print(f"An error occurred while marking message as read: {e}")

def read_email(processed_ids):
    results = service.users().messages().list(userId='me', labelIds=['INBOX'], q='is:unread').execute()
    messages = results.get('messages', [])

    if not messages:
        return None, None, None

    for message in messages:
        if message['id'] in processed_ids:
            continue
        msg = service.users().messages().get(userId='me', id=message['id']).execute()
        payload = msg['payload']
        headers = payload['headers']
        from_email = next(header['value'] for header in headers if header['name'] == 'From')

        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    return from_email, base64.urlsafe_b64decode(part['body']['data']).decode(), message['id']
        else:
            return from_email, base64.urlsafe_b64decode(payload['body']['data']).decode(), message['id']

    return None, None, None

def email_chat_bot():
    print("I am pickles the cat!")
    processed_ids = set()
    while True:
        from_email, user_message, message_id = read_email(processed_ids)
        if user_message:
            email_response = generate_email_response(user_message)
            send_email(from_email, "Re: Your message", email_response)
            print(f"Responded to {from_email}")
            processed_ids.add(message_id)
            mark_as_read(message_id)
        time.sleep(10)  # Wait for 10 seconds before checking for new emails

if __name__ == "__main__":
    email_chat_bot()