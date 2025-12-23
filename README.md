# 🕷️ Web Crawler Task Manager

A beautiful Streamlit application for managing AWS Serverless Web Crawler tasks. Build, save, and run web automation workflows with an intuitive visual interface.

![Python](https://img.shields.io/badge/Python-3.12+-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red)
![AWS](https://img.shields.io/badge/AWS-Serverless-orange)

## ✨ Features

- **🌐 Website Preview**: Load and preview target websites in an embedded iframe
- **📝 Visual Action Builder**: Build automation workflows without writing code
- **💾 Preset Management**: Save action chains to AWS S3 as reusable presets
- **🚀 One-Click Execution**: Run tasks by selecting a preset and clicking "Run"
- **📊 JSON Preview**: View and download task configurations in JSON format
- **🎨 Modern UI**: Dark theme with smooth animations and intuitive design

## 🖼️ Screenshots

```
┌─────────────────────────────────────────────────────────────────┐
│  🕷️ Web Crawler Task Manager                                    │
│  ─────────────────────────────────────────────────────────────  │
│                                                                  │
│  ┌─────────────────────┐  ┌─────────────────────┐               │
│  │   Website Preview   │  │   Action Builder    │               │
│  │   ┌─────────────┐   │  │                     │               │
│  │   │             │   │  │   [Action Type ▼]   │               │
│  │   │   iframe    │   │  │   [XPath input   ]  │               │
│  │   │             │   │  │   [+ Add Action]    │               │
│  │   └─────────────┘   │  │                     │               │
│  │   URL: [        ]   │  │   1. click → btn    │               │
│  └─────────────────────┘  │   2. fill → input   │               │
│                           │   3. screenshot     │               │
│                           └─────────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- AWS Account with configured credentials
- AWS CLI installed and configured
- Existing AWS infrastructure (S3 bucket, SQS queue)

### Installation

```bash
# Clone or download the project
cd crawler-app

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your AWS settings
```

### Running the App

```bash
# Set environment variables (or use .env file)
export AWS_REGION=us-west-1
export RESULTS_BUCKET=your-bucket-name
export SQS_QUEUE_URL=https://sqs.us-west-1.amazonaws.com/YOUR_ACCOUNT_ID/CrawlerTaskQueue

# Run Streamlit
streamlit run app.py
```

The app will open at `http://localhost:8501`

## 📖 User Guide

### 1. Configure AWS Settings

In the sidebar, enter your AWS configuration:
- **S3 Bucket**: Where presets and results are stored
- **SQS Queue URL**: The task queue for your crawler Lambda
- **AWS Region**: Your deployment region

### 2. Set Target URL

Enter the URL you want to crawl in the "Target URL" field. The website will load in the preview iframe (if the site allows embedding).

### 3. Build Actions

Use the Action Builder to add automation steps:

| Action | Description | Required Fields |
|--------|-------------|-----------------|
| **click** | Click an element | XPath |
| **fill** | Enter text into a field | XPath, Value |
| **wait** | Wait for element state | XPath, State |
| **extract** | Extract data from elements | XPath, Attribute, Name |
| **screenshot** | Capture page screenshot | Name |
| **login** | Authenticate with credentials | Username/Password/Submit XPaths |

### 4. Save as Preset

Click "Save Current as Preset" in the sidebar to save your action chain to S3.

### 5. Run Tasks

Go to the "Presets" tab, select a preset, and click "Run" to submit the task to your SQS queue.

## 🔧 Supported Actions

### Click
```json
{
  "type": "click",
  "xpath": "//button[@id='submit']",
  "wait_for_navigation": true
}
```

### Fill
```json
{
  "type": "fill",
  "xpath": "//input[@name='email']",
  "value": "user@example.com"
}
```

### Wait
```json
{
  "type": "wait",
  "xpath": "//div[@class='loading']",
  "state": "hidden"
}
```

### Extract
```json
{
  "type": "extract",
  "xpath": "//span[@class='price']",
  "attribute": "inner_text",
  "name": "product_price",
  "multiple": true
}
```

### Screenshot
```json
{
  "type": "screenshot",
  "name": "checkout-page",
  "full_page": true
}
```

### Login
```json
{
  "type": "login",
  "username_xpath": "//input[@id='email']",
  "password_xpath": "//input[@id='password']",
  "submit_xpath": "//button[@type='submit']"
}
```

## 📁 Project Structure

```
crawler-app/
├── app.py              # Main Streamlit application
├── requirements.txt    # Python dependencies
├── .env.example        # Environment template
└── README.md           # This file
```

## 🔐 Security Notes

1. **Credentials**: Login credentials are stored in AWS Secrets Manager, not in the app
2. **IAM Roles**: Ensure your AWS credentials have minimal required permissions
3. **S3 Encryption**: Enable server-side encryption on your S3 bucket
4. **VPC**: Consider running in a VPC for production deployments

### Required IAM Permissions

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::your-bucket-name",
        "arn:aws:s3:::your-bucket-name/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "sqs:SendMessage"
      ],
      "Resource": "arn:aws:sqs:us-west-1:*:CrawlerTaskQueue"
    }
  ]
}
```

## 🐛 Troubleshooting

### Website doesn't load in preview
Many websites block iframe embedding via `X-Frame-Options` or CSP headers. The crawler will still work when you run the task - it uses a headless browser.

### AWS connection error
1. Check your credentials are valid
2. Verify the region matches your resources
3. Ensure your IAM user/role has required permissions

### Preset not saving
1. Verify S3 bucket exists and is accessible
2. Check bucket name doesn't include `s3://` prefix
3. Ensure write permissions on the bucket

## 📄 License

MIT License - See LICENSE file

## 🤝 Contributing

Contributions welcome! Please submit pull requests or open issues for bugs/features.
