import json
import os
from pathlib import Path
from io import BytesIO

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

import pw_backend

TOKEN = os.environ.get("BOT_TOKEN")
SESSION_FILE = Path("session.json")

MENU = ReplyKeyboardMarkup(
    [
        ["Login to PW"],
        ["My Account", "My Batches"],
        ["Course Information", "Help"],
    ],
    resize_keyboard=True,
)


def load_sessions():
    if SESSION_FILE.exists():
        try:
            return json.loads(SESSION_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_session(user_id, token):
    sessions = load_sessions()
    sessions[str(user_id)] = token
    SESSION_FILE.write_text(json.dumps(sessions))


def get_session(user_id):
    return load_sessions().get(str(user_id))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    token = get_session(user_id)

    if token:
        context.user_data["pw_token"] = token

    await update.message.reply_text(
        "Welcome to PW Assistant!",
        reply_markup=MENU,
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = update.message.text.strip()
    data = context.user_data
    user_id = update.effective_user.id

    if not data.get("pw_token"):
        token = get_session(user_id)
        if token:
            data["pw_token"] = token

    if choice == "Login to PW":
        data["step"] = "phone"
        await update.message.reply_text(
            "Enter your registered 10-digit mobile number:"
        )
        return

    elif data.get("step") == "phone":
        phone = choice

        if not phone.isdigit() or len(phone) != 10:
            await update.message.reply_text(
                "Enter a valid 10-digit number."
            )
            return

        try:
            await pw_backend.send_otp(phone)
            data["phone"] = phone
            data["step"] = "otp"
            await update.message.reply_text(
                "OTP sent. Enter your OTP:"
            )
        except Exception as e:
            print("OTP ERROR:", repr(e))
            data["step"] = None
            await update.message.reply_text("OTP request failed.")
        return

    elif data.get("step") == "otp":
        otp = choice

        if not otp.isdigit():
            await update.message.reply_text("Enter the numeric OTP.")
            return

        try:
            token = await pw_backend.verify_otp(data["phone"], otp)
            data["pw_token"] = token
            data["step"] = None
            save_session(user_id, token)

            await update.message.reply_text(
                "PW login successful! Session saved.",
                reply_markup=MENU,
            )
        except Exception as e:
            print("LOGIN ERROR:", repr(e))
            await update.message.reply_text("Login failed. Check OTP.")
        return

    elif choice == "My Account":
        if data.get("pw_token"):
            await update.message.reply_text(
                "Your PW account is connected."
            )
        else:
            await update.message.reply_text("Login to PW first.")
        return

    elif choice == "My Batches":
        token = data.get("pw_token")

        if not token:
            await update.message.reply_text("Login to PW first.")
            return

        try:
            result = await pw_backend.get_batches(token)
            batches = result.get("data", [])

            if not batches:
                await update.message.reply_text("No batches found.")
                return

            data["batches"] = batches
            data["step"] = "batch"

            message = "📚 YOUR PW BATCHES\n\n"

            for i, batch in enumerate(batches, 1):
                name = batch.get("name", "Unknown Batch")
                language = batch.get("language", "Unknown")
                status = (
                    "Expired" if batch.get("isExpired") else "Active"
                )
                message += (
                    f"{i}. {name}\n"
                    f"   Language: {language}\n"
                    f"   Status: {status}\n\n"
                )

            await update.message.reply_text(message[:4000])

        except Exception as e:
            print("BATCH ERROR:", repr(e))
            await update.message.reply_text(
                "Could not retrieve batches."
            )
        return

    elif data.get("step") == "subject" and data.get("subjects"):
        if not choice.isdigit():
            await update.message.reply_text(
                "Enter a subject number."
            )
            return

        index = int(choice) - 1
        subjects = data["subjects"]

        if not 0 <= index < len(subjects):
            await update.message.reply_text(
                "Invalid subject number."
            )
            return

        subject = subjects[index]
        data["selected_subject"] = subject

        try:
            result = await pw_backend.get_topics(
                data["pw_token"],
                data["selected_batch"]["slug"],
                subject["slug"],
            )

            print("TOPICS RESPONSE:", result)

            topics = result.get("data", [])

            if isinstance(topics, dict):
                topics = topics.get("topics", [])

            data["topics"] = topics

            if not topics:
                await update.message.reply_text("No topics found.")
                return

            data["step"] = "topic"

            message = (
                f"📚 {subject.get('subject', 'Subject')}\n\n"
                "SELECT A TOPIC\n\n"
            )

            for i, topic in enumerate(topics, 1):
                name = topic.get(
                    "name",
                    topic.get("topic", "Unknown"),
                )
                message += f"{i}. {name}\n"

            await update.message.reply_text(message[:4000])

        except Exception as e:
            print("TOPICS ERROR:", repr(e))
            await update.message.reply_text(
                "Could not retrieve topics."
            )
        return

    elif data.get("step") == "batch" and data.get("batches"):
        if not choice.isdigit():
            await update.message.reply_text(
                "Enter a batch number."
            )
            return

        index = int(choice) - 1
        batches = data["batches"]

        if not 0 <= index < len(batches):
            await update.message.reply_text(
                "Invalid batch number."
            )
            return

        selected = batches[index]
        data["selected_batch"] = selected

        try:
            result = await pw_backend.get_batch_details(
                data["pw_token"],
                selected.get("slug"),
            )

            print("BATCH DETAILS:", result)

            subjects = result.get("data", {}).get("subjects", [])

            if not subjects:
                await update.message.reply_text("No subjects found.")
                return

            data["subjects"] = subjects
            data["step"] = "subject"

            message = "📚 SELECT A SUBJECT\n\n"

            for i, subject in enumerate(subjects, 1):
                name = subject.get("subject", "Unknown")
                count = subject.get("lectureCount", 0)
                message += f"{i}. {name} — {count} lectures\n"

            await update.message.reply_text(message[:4000])

        except Exception as e:
            print("DETAILS ERROR:", repr(e))
            await update.message.reply_text(
                "Could not retrieve batch details."
            )
        return

    elif data.get("step") == "topic":
        if not choice.isdigit():
            await update.message.reply_text("Enter a topic number.")
            return

        index = int(choice) - 1
        topics = data.get("topics", [])

        if not 0 <= index < len(topics):
            await update.message.reply_text("Invalid topic number.")
            return

        topic = topics[index]
        data["selected_topic"] = topic

        try:
            result = await pw_backend.get_contents(
                data["pw_token"],
                data["selected_batch"]["slug"],
                data["selected_subject"]["slug"],
                topic["slug"]
            )

            contents = result.get("data", [])
            if isinstance(contents, dict):
                contents = contents.get("contents", [])

            if not contents:
                await update.message.reply_text("No lectures found.")
                return

            data["lectures"] = contents
            data["step"] = "lecture"

            message = "SELECT A LECTURE\n\n"
            for i, video in enumerate(contents, 1):
                name = video.get("name", video.get("topic", "Unknown lecture"))
                if isinstance(video.get("videoDetails"), dict):
                    name = video["videoDetails"].get("name", name)
                message += f"{i}. {name}\n"

            await update.message.reply_text(message[:4000])

        except Exception as e:
            print("CONTENTS ERROR:", repr(e))
            await update.message.reply_text("Could not retrieve lectures.")
        return

    elif data.get("step") == "lecture":
        if not choice.isdigit():
            await update.message.reply_text("Enter a lecture number.")
            return

        index = int(choice) - 1
        lectures = data.get("lectures", [])

        if not 0 <= index < len(lectures):
            await update.message.reply_text("Invalid lecture number.")
            return

        lecture = lectures[index]
        data["selected_lecture"] = lecture

        try:
            result = await pw_backend.get_notes(
                data["pw_token"],
                data["selected_batch"]["slug"],
                data["selected_subject"]["slug"],
                data["selected_topic"]["slug"]
            )

            records = result.get("data", [])
            attachments = []

            for record in records:
                for homework in record.get("homeworkIds", []):
                    for attachment in homework.get("attachmentIds", []):
                        if attachment.get("name", "").lower().endswith(".pdf"):
                            attachments.append(attachment)

            if not attachments:
                await update.message.reply_text("No PDF attachments found.")
                return

            data["pdf_attachments"] = attachments
            data["step"] = "pdf"

            message = "PDF FILES FOR THIS TOPIC\n\n"
            for i, item in enumerate(attachments, 1):
                message += f"{i}. {item.get('name', 'PDF')}\n"

            message += "\nReply with a PDF number to receive it."
            await update.message.reply_text(message[:4000])

        except Exception as e:
            print("NOTES ERROR:", repr(e))
            await update.message.reply_text("Could not retrieve PDFs.")
        return

    elif data.get("step") == "pdf":
        if not choice.isdigit():
            await update.message.reply_text("Enter a PDF number.")
            return

        index = int(choice) - 1
        attachments = data.get("pdf_attachments", [])

        if not 0 <= index < len(attachments):
            await update.message.reply_text("Invalid PDF number.")
            return

        attachment = attachments[index]
        url = attachment["baseUrl"].rstrip("/") + "/" + attachment["key"].lstrip("/")
        filename = attachment.get("name", "notes.pdf")

        try:
            await update.message.reply_text("Downloading PDF...")
            async with pw_backend.httpx.AsyncClient(timeout=60) as client:
                response = await client.get(url)
                response.raise_for_status()

            await context.bot.send_document(
                chat_id=update.effective_chat.id,
                document=BytesIO(response.content),
                filename=filename
            )
        except Exception as e:
            print("PDF DOWNLOAD ERROR:", repr(e))
            await update.message.reply_text("Could not download this PDF.")
        return

    elif choice == "Help":
        await update.message.reply_text(
            "1. Login to PW\n"
            "2. Enter your registered number\n"
            "3. Enter OTP\n"
            "4. Select My Batches\n"
            "5. Select a subject\n"
            "6. Select a topic"
        )
        return

    else:
        await update.message.reply_text(
            "Please select an option from the menu."
        )


def main():
    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. Set it in the Termux environment."
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, menu)
    )

    print("PW Assistant is running!")
    app.run_polling(stop_signals=None)


if __name__ == "__main__":
    main()
