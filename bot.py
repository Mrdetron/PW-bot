
import json
import os
import re
from pathlib import Path
from io import BytesIO

import httpx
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
        ["My Batches", "My Account"],
        ["Help", "Logout"],
    ],
    resize_keyboard=True,
)


def load_sessions():
    try:
        if SESSION_FILE.exists():
            return json.loads(SESSION_FILE.read_text())
    except Exception:
        pass
    return {}


def save_session(user_id, token):
    sessions = load_sessions()
    sessions[str(user_id)] = token
    SESSION_FILE.write_text(json.dumps(sessions))


def remove_session(user_id):
    sessions = load_sessions()
    sessions.pop(str(user_id), None)
    SESSION_FILE.write_text(json.dumps(sessions))


def get_data(result, key=None):
    data = result.get("data", []) if isinstance(result, dict) else []
    if isinstance(data, dict) and key:
        return data.get(key, [])
    return data


def numbered(title, items, name_function):
    lines = [title, ""]
    for i, item in enumerate(items, 1):
        lines.append(f"{i}. {name_function(item)}")
    return "\n".join(lines)


async def send_long(update, message):
    current = ""

    for line in message.splitlines():
        if len(current) + len(line) + 1 > 3800:
            await update.message.reply_text(current)
            current = ""

        current += line + "\n"

    if current:
        await update.message.reply_text(current)


def parse_selection(value, total):
    value = value.strip().lower()

    if value == "all":
        return list(range(total))

    selected = set()

    for part in value.split(","):
        part = part.strip()

        if "-" in part:
            start, end = map(int, part.split("-"))
            if start < 1 or end < start or end > total:
                raise ValueError("Invalid range")
            selected.update(range(start - 1, end))
        else:
            number = int(part)
            if number < 1 or number > total:
                raise ValueError("Invalid number")
            selected.add(number - 1)

    return sorted(selected)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    token = load_sessions().get(str(user_id))

    context.user_data.clear()

    if token:
        context.user_data["pw_token"] = token
        await update.message.reply_text(
            "Welcome back to PW Assistant!",
            reply_markup=MENU,
        )
    else:
        await update.message.reply_text(
            "Welcome to PW Assistant!\nChoose Login to PW.",
            reply_markup=ReplyKeyboardMarkup(
                [["Login to PW"]],
                resize_keyboard=True,
            ),
        )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = update.message.text.strip()
    data = context.user_data
    user_id = update.effective_user.id

    if choice.lower() == "cancel":
        data["step"] = None
        await update.message.reply_text("Cancelled.", reply_markup=MENU)
        return

    if choice.lower() == "back":
        step = data.get("step")

        if step == "subject":
            data["step"] = "batch"
            await send_long(
                update,
                numbered("SELECT A BATCH", data["batches"],
                         lambda x: x.get("name", "Unknown"))
            )
        elif step == "resource":
            data["step"] = "subject"
            await send_long(
                update,
                numbered("SELECT A SUBJECT", data["subjects"],
                         lambda x: x.get("subject", "Unknown"))
            )
        elif step in ("pdf", "video"):
            data["step"] = "resource"
            await update.message.reply_text(
                "1. PDFs\n2. Videos\n\nEnter 1 or 2."
            )
        else:
            data["step"] = None
            await update.message.reply_text("Main menu.", reply_markup=MENU)
        return

    if choice == "Login to PW":
        data["step"] = "phone"
        await update.message.reply_text(
            "Enter your registered 10-digit mobile number."
        )
        return

    if data.get("step") == "phone":
        if not choice.isdigit() or len(choice) != 10:
            await update.message.reply_text("Enter a valid 10-digit number.")
            return

        try:
            await pw_backend.send_otp(choice)
            data["phone"] = choice
            data["step"] = "otp"
            await update.message.reply_text("OTP sent. Enter your OTP.")
        except Exception as e:
            print("OTP ERROR:", repr(e))
            await update.message.reply_text("OTP request failed.")
        return

    if data.get("step") == "otp":
        if not choice.isdigit():
            await update.message.reply_text("Enter numeric OTP.")
            return

        try:
            token = await pw_backend.verify_otp(data["phone"], choice)
            data["pw_token"] = token
            data["step"] = None
            save_session(user_id, token)

            await update.message.reply_text(
                "PW login successful. Session saved.",
                reply_markup=MENU,
            )
        except Exception as e:
            print("LOGIN ERROR:", repr(e))
            await update.message.reply_text("Login failed. Check OTP.")
        return

    token = data.get("pw_token") or load_sessions().get(str(user_id))

    if token:
        data["pw_token"] = token

    if choice == "Logout":
        remove_session(user_id)
        data.clear()
        await update.message.reply_text("Logged out.", reply_markup=MENU)
        return

    if choice == "My Account":
        await update.message.reply_text(
            "Your PW account is connected."
            if token else "Login to PW first."
        )
        return

    if choice == "Help":
        await update.message.reply_text(
            "1. Login to PW\n"
            "2. Select My Batches\n"
            "3. Select a batch\n"
            "4. Select a subject\n"
            "5. Choose PDFs or Videos\n\n"
            "PDF selections:\n"
            "all\n1-6\n1,3,5\n2-5,8,10\n\n"
            "Type back to return or cancel to stop."
        )
        return

    if choice == "My Batches":
        if not token:
            await update.message.reply_text("Login to PW first.")
            return

        try:
            result = await pw_backend.get_batches(token)
            batches = get_data(result)

            if not batches:
                await update.message.reply_text("No batches found.")
                return

            data["batches"] = batches
            data["step"] = "batch"

            await send_long(
                update,
                numbered(
                    "YOUR PURCHASED BATCHES",
                    batches,
                    lambda x: x.get("name", "Unknown batch"),
                ) + "\nEnter a batch number or type back."
            )
        except Exception as e:
            print("BATCH ERROR:", repr(e))
            await update.message.reply_text("Could not retrieve batches.")
        return

    if data.get("step") == "batch":
        if not choice.isdigit():
            await update.message.reply_text("Enter a batch number.")
            return

        index = int(choice) - 1
        batches = data.get("batches", [])

        if not 0 <= index < len(batches):
            await update.message.reply_text("Invalid batch number.")
            return

        selected = batches[index]
        data["selected_batch"] = selected

        try:
            result = await pw_backend.get_batch_details(
                token, selected["slug"]
            )
            subjects = get_data(result, "subjects")

            if not subjects:
                await update.message.reply_text("No subjects found.")
                return

            data["subjects"] = subjects
            data["step"] = "subject"

            await send_long(
                update,
                f"SELECTED BATCH: {selected.get('name', 'Unknown')}\n\n"
                + numbered(
                    "SELECT A SUBJECT",
                    subjects,
                    lambda x: (
                        f"{x.get('subject', 'Unknown')} "
                        f"({x.get('lectureCount', 0)} lectures)"
                    ),
                )
                + "\nEnter a subject number or type back."
            )
        except Exception as e:
            print("DETAILS ERROR:", repr(e))
            await update.message.reply_text("Could not retrieve subjects.")
        return

    if data.get("step") == "subject":
        if not choice.isdigit():
            await update.message.reply_text("Enter a subject number.")
            return

        index = int(choice) - 1
        subjects = data.get("subjects", [])

        if not 0 <= index < len(subjects):
            await update.message.reply_text("Invalid subject number.")
            return

        subject = subjects[index]
        data["selected_subject"] = subject
        data["step"] = "resource"

        await update.message.reply_text(
            f"SELECTED SUBJECT: {subject.get('subject', 'Unknown')}\n\n"
            "1. PDFs\n"
            "2. Videos\n\n"
            "Enter 1 or 2, or type back."
        )
        return

    if data.get("step") == "resource":
        if choice not in ("1", "2"):
            await update.message.reply_text("Enter 1 for PDFs or 2 for Videos.")
            return

        subject = data["selected_subject"]

        try:
            result = await pw_backend.get_topics(
                token,
                data["selected_batch"]["slug"],
                subject["slug"],
            )
            topics = get_data(result, "topics")

            if not topics:
                await update.message.reply_text("No topics found.")
                return

            if choice == "1":
                await update.message.reply_text(
                    "Collecting PDFs from all topics. Please wait..."
                )

                attachments = []
                seen = set()

                for topic in topics:
                    notes_result = await pw_backend.get_notes(
                        token,
                        data["selected_batch"]["slug"],
                        subject["slug"],
                        topic["slug"],
                    )

                    records = get_data(notes_result)

                    if isinstance(records, dict):
                        records = records.get("contents", [])

                    for record in records:
                        for homework in record.get("homeworkIds", []):
                            for attachment in homework.get("attachmentIds", []):
                                name = attachment.get("name", "")
                                key = attachment.get("key")

                                if (
                                    name.lower().endswith(".pdf")
                                    and key
                                    and key not in seen
                                ):
                                    seen.add(key)
                                    attachments.append(attachment)

                if not attachments:
                    await update.message.reply_text(
                        "No PDFs found for this subject."
                    )
                    return

                data["pdf_attachments"] = attachments
                data["step"] = "pdf"

                message = numbered(
                    f"AVAILABLE PDFs — {subject.get('subject', 'Subject')}",
                    attachments,
                    lambda x: x.get("name", "Unnamed PDF"),
                )

                message += (
                    f"\nTotal PDFs: {len(attachments)}\n\n"
                    "all = Download all\n"
                    "1-6 = Download a range\n"
                    "1,3,5 = Selected files\n"
                    "2-5,8,10 = Mixed selection\n\n"
                    "Enter your selection or type back."
                )

                await send_long(update, message)

            else:
                await update.message.reply_text(
                    "Loading lecture list. Please wait..."
                )

                lectures = []

                for topic in topics:
                    result = await pw_backend.get_contents(
                        token,
                        data["selected_batch"]["slug"],
                        subject["slug"],
                        topic["slug"],
                    )

                    items = get_data(result)

                    if isinstance(items, dict):
                        items = items.get("contents", [])

                    for item in items:
                        details = item.get("videoDetails") or {}

                        lectures.append({
                            "name": details.get(
                                "name",
                                item.get("topic", "Lecture")
                            ),
                            "duration": details.get("duration", "Unknown"),
                        })

                data["lectures"] = lectures
                data["step"] = "video"

                if not lectures:
                    await update.message.reply_text("No lectures found.")
                    return

                message = numbered(
                    f"AVAILABLE VIDEOS — {subject.get('subject', 'Subject')}",
                    lectures,
                    lambda x: f"{x['name']} [{x['duration']}]",
                )

                message += (
                    "\n\nVideo catalogue only. Protected video downloads "
                    "are not currently available."
                )
                await send_long(update, message)

        except Exception as e:
            print("RESOURCE ERROR:", repr(e))
            await update.message.reply_text(
                "Could not retrieve subject content."
            )
        return

    if data.get("step") == "pdf":
        attachments = data.get("pdf_attachments", [])

        try:
            selected_indices = parse_selection(choice, len(attachments))
        except (ValueError, TypeError):
            await update.message.reply_text(
                f"Invalid selection. Available PDF numbers: 1-{len(attachments)}"
            )
            return

        await update.message.reply_text(
            f"Downloading {len(selected_indices)} PDF(s)..."
        )

        successful = 0
        failed = []

        for index in selected_indices:
            attachment = attachments[index]
            name = attachment.get("name", "notes.pdf")

            try:
                url = (
                    attachment["baseUrl"].rstrip("/")
                    + "/"
                    + attachment["key"].lstrip("/")
                )

                async with httpx.AsyncClient(
                    timeout=90,
                    follow_redirects=True
                ) as client:
                    response = await client.get(url)
                    response.raise_for_status()

                await context.bot.send_document(
                    chat_id=update.effective_chat.id,
                    document=BytesIO(response.content),
                    filename=name,
                    read_timeout=120,
                    write_timeout=120,
                )

                successful += 1

            except Exception as e:
                print("PDF ERROR:", name, repr(e))
                failed.append(name)

        summary = (
            f"DOWNLOAD FINISHED\n\n"
            f"Successful: {successful}\n"
            f"Failed: {len(failed)}"
        )

        if failed:
            summary += "\n\nFailed files:\n" + "\n".join(failed[:15])

        summary += "\n\nSelect more PDFs or type back."
        await update.message.reply_text(summary)
        return

    if data.get("step") == "video":
        await update.message.reply_text(
            "Videos are currently listed only. "
            "Protected PW video downloads are unavailable."
        )
        return

    await update.message.reply_text(
        "Choose an option from the menu.",
        reply_markup=MENU,
    )


def main():
    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. Set it in the Termux environment."
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu))

    print("PW Assistant is running!")
    app.run_polling(stop_signals=None)


if __name__ == "__main__":
    main()
