
import os
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
from google.cloud import storage
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

# Load environment variables
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Google Cloud configuration
BUCKET_NAME = "multicloudsync-files-2026"

# Azure configuration
AZURE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
AZURE_CONTAINER_NAME = os.getenv(
    "AZURE_CONTAINER_NAME", "multicloud-files"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@app.route("/")
def home():

    files = os.listdir(UPLOAD_FOLDER)

    gcs_status = request.args.get(
        "gcs", "Ready for uploads"
    )

    azure_status = request.args.get(
        "azure", "Ready for uploads"
    )

    return render_template(
        "index.html",
        files=files,
        gcs_status=gcs_status,
        azure_status=azure_status
    )


@app.route("/upload", methods=["POST"])
def upload_file():

    if "file" not in request.files:
        return "No file selected", 400

    file = request.files["file"]

    if file.filename == "":
        return "Please select a file", 400

    filename = secure_filename(file.filename)

    if not filename:
        return "Invalid filename", 400

    local_path = os.path.join(UPLOAD_FOLDER, filename)

    # 1. Save file locally
    file.save(local_path)

    print("Local upload successful:", filename)

    # 2. Upload to Google Cloud Storage
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)
        blob = bucket.blob(filename)

        blob.upload_from_filename(local_path)

        gcs_status = "Connected"

        print("Google Cloud upload successful:", filename)

    except Exception as error:
        gcs_status = "Upload failed"
        print("Google Cloud upload failed:", error)

    # 3. Upload to Azure Blob Storage
    try:
        if not AZURE_CONNECTION_STRING:
            raise ValueError("Azure connection string is missing")

        blob_service_client = (
            BlobServiceClient.from_connection_string(
                AZURE_CONNECTION_STRING
            )
        )

        blob_client = blob_service_client.get_blob_client(
            container=AZURE_CONTAINER_NAME,
            blob=filename
        )

        with open(local_path, "rb") as data:
            blob_client.upload_blob(data, overwrite=True)

        azure_status = "Connected"

        print("Azure Blob upload successful:", filename)

    except Exception as error:
        azure_status = "Upload failed"
        print("Azure Blob upload failed:", error)

    # Return results to dashboard
    return redirect(
        url_for(
            "home",
            gcs=gcs_status,
            azure=azure_status
        )
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
