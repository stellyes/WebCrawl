"""
AWS Serverless Web Crawler - Task Manager
A Streamlit application for managing web crawling tasks with visual action builder.
"""

import streamlit as st
import json
import boto3
import uuid
from datetime import datetime
from typing import Optional, Dict, List, Any
import os
import hashlib

# Import utilities
try:
    from utils import (
        S3PresetManager, SQSTaskQueue, CrawlTask, CrawlAction,
        validate_xpath, ACTION_TEMPLATES
    )
    UTILS_AVAILABLE = True
except ImportError:
    UTILS_AVAILABLE = False

# Page configuration
st.set_page_config(
    page_title="Web Crawler Task Manager",
    page_icon="🕷️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Authentication Configuration
def get_password_hash():
    """Get the password hash from environment or use default."""
    # Default password is "admin" - CHANGE THIS!
    default_hash = "8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918"  # SHA256 of "admin"
    return os.environ.get('APP_PASSWORD_HASH', default_hash)


def hash_password(password: str) -> str:
    """Hash a password using SHA256."""
    return hashlib.sha256(password.encode()).hexdigest()


def check_password():
    """Returns True if the user has entered the correct password."""

    def password_entered():
        """Checks whether a password entered by the user is correct."""
        if hash_password(st.session_state["password"]) == get_password_hash():
            st.session_state["password_correct"] = True
            del st.session_state["password"]  # Don't store the password
        else:
            st.session_state["password_correct"] = False

    # Return True if password is validated
    if st.session_state.get("password_correct", False):
        return True

    # Show login form
    st.markdown('<h1 class="main-header">🔐 Web Crawler Login</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Enter Password to Access</p>', unsafe_allow_html=True)

    st.markdown("---")

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.markdown("""
        <div style="
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 2rem;
            margin-top: 3rem;
        ">
        """, unsafe_allow_html=True)

        st.text_input(
            "Password",
            type="password",
            on_change=password_entered,
            key="password",
            placeholder="Enter your password"
        )

        if "password_correct" in st.session_state and not st.session_state["password_correct"]:
            st.error("😕 Password incorrect. Please try again.")

        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("""
        <div style="text-align: center; margin-top: 2rem; color: var(--text-muted); font-size: 0.85rem;">
            <p>🔒 Secure access to Web Crawler Task Manager</p>
        </div>
        """, unsafe_allow_html=True)

    return False

# Custom CSS for distinctive styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Outfit:wght@300;400;600;700&display=swap');
    
    :root {
        --bg-dark: #0a0a0f;
        --bg-card: #12121a;
        --accent-cyan: #00d4ff;
        --accent-purple: #a855f7;
        --accent-green: #22c55e;
        --accent-orange: #f97316;
        --text-primary: #f0f0f5;
        --text-muted: #6b7280;
        --border-color: #1f1f2e;
    }
    
    .stApp {
        background: linear-gradient(135deg, var(--bg-dark) 0%, #0f0f1a 100%);
    }
    
    .main-header {
        font-family: 'Outfit', sans-serif;
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, var(--accent-cyan) 0%, var(--accent-purple) 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin-bottom: 0.5rem;
    }
    
    .sub-header {
        font-family: 'JetBrains Mono', monospace;
        color: var(--text-muted);
        font-size: 0.9rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
    }
    
    .action-card {
        background: var(--bg-card);
        border: 1px solid var(--border-color);
        border-radius: 12px;
        padding: 1.25rem;
        margin: 0.75rem 0;
        transition: all 0.2s ease;
        position: relative;
        overflow: hidden;
    }
    
    .action-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        width: 4px;
        height: 100%;
        background: linear-gradient(180deg, var(--accent-cyan) 0%, var(--accent-purple) 100%);
    }
    
    .action-card:hover {
        border-color: var(--accent-cyan);
        box-shadow: 0 0 20px rgba(0, 212, 255, 0.1);
    }
    
    .action-type {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600;
        color: var(--accent-cyan);
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    .preset-card {
        background: linear-gradient(135deg, var(--bg-card) 0%, #1a1a2e 100%);
        border: 1px solid var(--border-color);
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
        cursor: pointer;
        transition: all 0.3s ease;
    }
    
    .preset-card:hover {
        transform: translateY(-2px);
        border-color: var(--accent-purple);
        box-shadow: 0 8px 30px rgba(168, 85, 247, 0.15);
    }
    
    .preset-name {
        font-family: 'Outfit', sans-serif;
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--text-primary);
    }
    
    .preset-url {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        color: var(--text-muted);
        word-break: break-all;
    }
    
    .run-button {
        background: linear-gradient(135deg, var(--accent-green) 0%, #16a34a 100%);
        color: white;
        font-family: 'Outfit', sans-serif;
        font-weight: 600;
        padding: 0.75rem 2rem;
        border-radius: 8px;
        border: none;
        cursor: pointer;
        transition: all 0.2s ease;
    }
    
    .run-button:hover {
        transform: scale(1.02);
        box-shadow: 0 4px 20px rgba(34, 197, 94, 0.4);
    }
    
    .status-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.7rem;
        font-weight: 600;
        text-transform: uppercase;
    }
    
    .status-queued {
        background: rgba(249, 115, 22, 0.2);
        color: var(--accent-orange);
        border: 1px solid var(--accent-orange);
    }
    
    .status-success {
        background: rgba(34, 197, 94, 0.2);
        color: var(--accent-green);
        border: 1px solid var(--accent-green);
    }
    
    .iframe-container {
        border: 2px solid var(--border-color);
        border-radius: 12px;
        overflow: hidden;
        background: white;
    }
    
    .code-preview {
        background: #1a1a2e;
        border: 1px solid var(--border-color);
        border-radius: 8px;
        padding: 1rem;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.8rem;
        overflow-x: auto;
    }
    
    /* Streamlit overrides */
    .stButton > button {
        font-family: 'Outfit', sans-serif;
        font-weight: 600;
        border-radius: 8px;
        transition: all 0.2s ease;
    }
    
    .stSelectbox > div > div {
        background: var(--bg-card);
        border-color: var(--border-color);
    }
    
    .stTextInput > div > div > input {
        background: var(--bg-card);
        border-color: var(--border-color);
        font-family: 'JetBrains Mono', monospace;
    }
    
    div[data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--bg-dark) 0%, #0f0f1a 100%);
        border-right: 1px solid var(--border-color);
    }
    
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    
    .stTabs [data-baseweb="tab"] {
        font-family: 'Outfit', sans-serif;
        font-weight: 600;
        border-radius: 8px 8px 0 0;
    }
</style>
""", unsafe_allow_html=True)


# AWS Configuration - Initialize clients
@st.cache_resource
def get_aws_clients():
    """Initialize AWS clients with error handling."""
    try:
        region = os.environ.get('AWS_REGION', 'us-west-1')
        s3_client = boto3.client('s3', region_name=region)
        sqs_client = boto3.client('sqs', region_name=region)
        return s3_client, sqs_client, None
    except Exception as e:
        return None, None, str(e)


def load_presets_from_s3(s3_client, bucket_name: str) -> list:
    """Load all preset configurations from S3."""
    presets = []
    try:
        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix='presets/'
        )
        for obj in response.get('Contents', []):
            if obj['Key'].endswith('.json'):
                preset_obj = s3_client.get_object(Bucket=bucket_name, Key=obj['Key'])
                preset_data = json.loads(preset_obj['Body'].read().decode('utf-8'))
                preset_data['_s3_key'] = obj['Key']
                presets.append(preset_data)
    except Exception as e:
        st.error(f"Error loading presets: {e}")
    return presets


def save_preset_to_s3(s3_client, bucket_name: str, preset_name: str, preset_data: dict) -> bool:
    """Save a preset configuration to S3."""
    try:
        key = f"presets/{preset_name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:8]}.json"
        preset_data['_created_at'] = datetime.now().isoformat()
        preset_data['_name'] = preset_name
        
        s3_client.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=json.dumps(preset_data, indent=2),
            ContentType='application/json'
        )
        return True
    except Exception as e:
        st.error(f"Error saving preset: {e}")
        return False


def submit_task_to_sqs(sqs_client, queue_url: str, task_data: dict) -> Optional[str]:
    """Submit a crawl task to SQS queue."""
    try:
        task_id = f"task-{uuid.uuid4().hex[:12]}"
        task_data['task_id'] = task_id
        
        response = sqs_client.send_message(
            QueueUrl=queue_url,
            MessageBody=json.dumps(task_data),
            MessageAttributes={
                'TaskId': {
                    'DataType': 'String',
                    'StringValue': task_id
                }
            }
        )
        return response.get('MessageId')
    except Exception as e:
        st.error(f"Error submitting task: {e}")
        return None


def render_action_builder():
    """Render the visual action builder interface."""
    st.markdown('<p class="sub-header">Action Builder</p>', unsafe_allow_html=True)
    
    # Initialize session state for actions
    if 'actions' not in st.session_state:
        st.session_state.actions = []
    
    # Action type selector
    col1, col2 = st.columns([2, 1])
    
    with col1:
        action_type = st.selectbox(
            "Action Type",
            ["click", "fill", "wait", "extract", "screenshot", "login"],
            key="new_action_type"
        )
    
    with col2:
        st.write("")  # Spacing
        st.write("")
        add_action = st.button("➕ Add Action", use_container_width=True)
    
    # Action-specific fields
    action_data = {"type": action_type}
    
    if action_type == "click":
        action_data["xpath"] = st.text_input(
            "XPath Selector",
            placeholder="//button[@id='submit']",
            key="click_xpath"
        )
        action_data["wait_for_navigation"] = st.checkbox("Wait for navigation", key="click_wait")
        
    elif action_type == "fill":
        action_data["xpath"] = st.text_input(
            "XPath Selector",
            placeholder="//input[@name='search']",
            key="fill_xpath"
        )
        action_data["value"] = st.text_input(
            "Value to enter",
            placeholder="Enter text...",
            key="fill_value"
        )
        
    elif action_type == "wait":
        action_data["xpath"] = st.text_input(
            "XPath Selector",
            placeholder="//div[@class='loading']",
            key="wait_xpath"
        )
        action_data["state"] = st.selectbox(
            "Wait State",
            ["visible", "hidden", "attached", "detached"],
            key="wait_state"
        )
        
    elif action_type == "extract":
        action_data["xpath"] = st.text_input(
            "XPath Selector",
            placeholder="//span[@class='price']",
            key="extract_xpath"
        )
        action_data["attribute"] = st.selectbox(
            "Attribute",
            ["inner_text", "href", "src", "value", "class"],
            key="extract_attr"
        )
        action_data["name"] = st.text_input(
            "Variable Name",
            placeholder="extracted_data",
            key="extract_name"
        )
        action_data["multiple"] = st.checkbox("Extract multiple elements", key="extract_multiple")
        
    elif action_type == "screenshot":
        action_data["name"] = st.text_input(
            "Screenshot Name",
            placeholder="page-screenshot",
            key="screenshot_name"
        )
        action_data["full_page"] = st.checkbox("Full page screenshot", value=True, key="screenshot_full")
        
    elif action_type == "login":
        st.info("💡 Login uses credentials from AWS Secrets Manager")
        action_data["username_xpath"] = st.text_input(
            "Username Field XPath",
            placeholder="//input[@id='email']",
            key="login_user_xpath"
        )
        action_data["password_xpath"] = st.text_input(
            "Password Field XPath",
            placeholder="//input[@id='password']",
            key="login_pass_xpath"
        )
        action_data["submit_xpath"] = st.text_input(
            "Submit Button XPath",
            placeholder="//button[@type='submit']",
            key="login_submit_xpath"
        )
    
    # Add action to list
    if add_action:
        # Validate required fields
        valid = True
        if action_type in ["click", "fill", "wait", "extract"] and not action_data.get("xpath"):
            st.error("XPath selector is required")
            valid = False
        if action_type == "fill" and not action_data.get("value"):
            st.error("Value is required for fill action")
            valid = False
        if action_type == "extract" and not action_data.get("name"):
            st.error("Variable name is required for extract action")
            valid = False
        if action_type == "login":
            if not all([action_data.get("username_xpath"), 
                       action_data.get("password_xpath"), 
                       action_data.get("submit_xpath")]):
                st.error("All XPath fields are required for login")
                valid = False
        
        if valid:
            st.session_state.actions.append(action_data)
            st.success(f"Added {action_type} action")
            st.rerun()
    
    return st.session_state.actions


def render_action_list(actions: list):
    """Render the list of recorded actions."""
    if not actions:
        st.markdown("""
        <div style="text-align: center; padding: 3rem; color: #6b7280;">
            <p style="font-size: 3rem; margin-bottom: 1rem;">🎯</p>
            <p style="font-family: 'Outfit', sans-serif; font-size: 1.1rem;">No actions recorded yet</p>
            <p style="font-size: 0.85rem;">Use the Action Builder to add your first action</p>
        </div>
        """, unsafe_allow_html=True)
        return
    
    st.markdown(f'<p class="sub-header">Recorded Actions ({len(actions)})</p>', unsafe_allow_html=True)
    
    for idx, action in enumerate(actions):
        with st.container():
            col1, col2, col3 = st.columns([0.5, 4, 0.5])
            
            with col1:
                st.markdown(f"""
                <div style="
                    background: linear-gradient(135deg, #00d4ff 0%, #a855f7 100%);
                    color: white;
                    width: 28px;
                    height: 28px;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-family: 'JetBrains Mono', monospace;
                    font-weight: 700;
                    font-size: 0.8rem;
                ">{idx + 1}</div>
                """, unsafe_allow_html=True)
            
            with col2:
                action_icons = {
                    "click": "🖱️",
                    "fill": "⌨️",
                    "wait": "⏳",
                    "extract": "📤",
                    "screenshot": "📸",
                    "login": "🔐"
                }
                icon = action_icons.get(action["type"], "⚡")
                
                details = []
                if "xpath" in action:
                    details.append(f"xpath: `{action['xpath'][:50]}...`" if len(action.get('xpath', '')) > 50 else f"xpath: `{action.get('xpath', '')}`")
                if "value" in action:
                    details.append(f"value: `{action['value']}`")
                if "name" in action:
                    details.append(f"name: `{action['name']}`")
                if action.get("full_page"):
                    details.append("full page")
                if action.get("multiple"):
                    details.append("multiple")
                
                st.markdown(f"""
                <div class="action-card">
                    <span class="action-type">{icon} {action["type"]}</span>
                    <p style="margin: 0.5rem 0 0 0; font-size: 0.85rem; color: #9ca3af; font-family: 'JetBrains Mono', monospace;">
                        {' • '.join(details) if details else 'No additional parameters'}
                    </p>
                </div>
                """, unsafe_allow_html=True)
            
            with col3:
                if st.button("🗑️", key=f"delete_{idx}", help="Remove action"):
                    st.session_state.actions.pop(idx)
                    st.rerun()
    
    # Clear all button
    if st.button("🗑️ Clear All Actions", use_container_width=True):
        st.session_state.actions = []
        st.rerun()


def render_preset_manager(s3_client, bucket_name: str, sqs_client, queue_url: str):
    """Render the preset management interface."""
    st.markdown('<p class="sub-header">Saved Presets</p>', unsafe_allow_html=True)
    
    # Load presets
    presets = load_presets_from_s3(s3_client, bucket_name) if s3_client else []
    
    if not presets:
        st.info("No saved presets yet. Create one using the Action Builder!")
        return
    
    # Initialize selected preset in session state
    if 'selected_preset' not in st.session_state:
        st.session_state.selected_preset = None
    
    for preset in presets:
        preset_name = preset.get('_name', 'Unnamed Preset')
        preset_url = preset.get('url', 'No URL')
        action_count = len(preset.get('actions', []))
        created = preset.get('_created_at', 'Unknown')
        
        with st.container():
            col1, col2 = st.columns([4, 1])
            
            with col1:
                st.markdown(f"""
                <div class="preset-card">
                    <p class="preset-name">{preset_name}</p>
                    <p class="preset-url">{preset_url}</p>
                    <p style="margin-top: 0.5rem; color: #6b7280; font-size: 0.8rem;">
                        {action_count} actions • Created: {created[:10] if len(created) > 10 else created}
                    </p>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.write("")  # Spacing
                st.write("")
                if st.button("▶️ Run", key=f"run_{preset.get('_s3_key', '')}", use_container_width=True):
                    st.session_state.selected_preset = preset
                    
                if st.button("📋 Load", key=f"load_{preset.get('_s3_key', '')}", use_container_width=True):
                    # Load preset into action builder
                    st.session_state.actions = preset.get('actions', [])
                    st.session_state.target_url = preset.get('url', '')
                    st.success(f"Loaded preset: {preset_name}")
                    st.rerun()
    
    # Run confirmation
    if st.session_state.selected_preset:
        st.markdown("---")
        st.markdown("### 🚀 Ready to Run")
        
        preset = st.session_state.selected_preset
        st.json(preset)
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ Confirm & Submit to Queue", use_container_width=True, type="primary"):
                if sqs_client and queue_url:
                    # Prepare task data (remove internal fields)
                    task_data = {k: v for k, v in preset.items() if not k.startswith('_')}
                    message_id = submit_task_to_sqs(sqs_client, queue_url, task_data)
                    if message_id:
                        st.success(f"✅ Task submitted! Message ID: {message_id}")
                        st.session_state.selected_preset = None
                else:
                    st.error("SQS client not configured")
        
        with col2:
            if st.button("❌ Cancel", use_container_width=True):
                st.session_state.selected_preset = None
                st.rerun()


def render_website_preview():
    """Render the website preview iframe."""
    st.markdown('<p class="sub-header">Website Preview</p>', unsafe_allow_html=True)
    
    # URL input
    if 'target_url' not in st.session_state:
        st.session_state.target_url = ""
    
    url = st.text_input(
        "Target URL",
        value=st.session_state.target_url,
        placeholder="https://example.com",
        key="url_input"
    )
    
    if url:
        st.session_state.target_url = url
        
        st.warning("""
        ⚠️ **Note**: Many websites block iframe embedding for security reasons. 
        If the preview doesn't load, the crawler will still work when you run the task.
        """)
        
        # Iframe container
        st.markdown(f"""
        <div class="iframe-container">
            <iframe 
                src="{url}" 
                width="100%" 
                height="600" 
                style="border: none;"
                sandbox="allow-scripts allow-same-origin allow-forms"
            ></iframe>
        </div>
        """, unsafe_allow_html=True)
        
        # XPath helper
        with st.expander("🔍 XPath Helper"):
            st.markdown("""
            **Common XPath patterns:**
            
            | Element | XPath |
            |---------|-------|
            | By ID | `//input[@id='email']` |
            | By class | `//div[@class='container']` |
            | By name | `//input[@name='username']` |
            | By text | `//button[text()='Submit']` |
            | Contains class | `//div[contains(@class, 'active')]` |
            | Contains text | `//span[contains(text(), 'Price')]` |
            | Nth child | `(//div[@class='item'])[1]` |
            
            💡 **Tip**: Use your browser's DevTools (F12) → Elements → Right-click → Copy → Copy XPath
            """)
    else:
        st.markdown("""
        <div style="
            border: 2px dashed #1f1f2e;
            border-radius: 12px;
            padding: 4rem;
            text-align: center;
            color: #6b7280;
        ">
            <p style="font-size: 3rem; margin-bottom: 1rem;">🌐</p>
            <p style="font-family: 'Outfit', sans-serif; font-size: 1.1rem;">Enter a URL to preview the website</p>
        </div>
        """, unsafe_allow_html=True)


def render_json_preview():
    """Render the JSON preview of the current task configuration."""
    st.markdown('<p class="sub-header">Task Configuration (JSON)</p>', unsafe_allow_html=True)
    
    actions = st.session_state.get('actions', [])
    url = st.session_state.get('target_url', '')
    
    task_config = {
        "url": url,
        "actions": actions,
        "config": {
            "timeout": 30000,
            "wait_until": "networkidle",
            "viewport": {
                "width": 1440,
                "height": 900
            }
        },
        "metadata": {
            "created_at": datetime.now().isoformat(),
            "source": "streamlit-task-manager"
        }
    }
    
    st.code(json.dumps(task_config, indent=2), language="json")
    
    # Download button
    st.download_button(
        label="📥 Download JSON",
        data=json.dumps(task_config, indent=2),
        file_name=f"crawler-task-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json",
        mime="application/json",
        use_container_width=True
    )


def main():
    """Main application entry point."""
    # Check authentication first
    if not check_password():
        st.stop()  # Stop execution if not authenticated

    # Header
    st.markdown('<h1 class="main-header">🕷️ Web Crawler Task Manager</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">AWS Serverless Web Automation</p>', unsafe_allow_html=True)
    st.markdown("---")
    
    # Sidebar - Configuration
    with st.sidebar:
        st.markdown("## ⚙️ Configuration")

        # Logout button
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state["password_correct"] = False
            st.rerun()

        st.markdown("---")

        # AWS Configuration
        with st.expander("🔧 AWS Settings", expanded=True):
            bucket_name = st.text_input(
                "S3 Bucket",
                value=os.environ.get('RESULTS_BUCKET', ''),
                placeholder="my-crawler-bucket",
                help="S3 bucket for storing presets and results"
            )
            
            queue_url = st.text_input(
                "SQS Queue URL",
                value=os.environ.get('SQS_QUEUE_URL', ''),
                placeholder="https://sqs.us-west-1.amazonaws.com/...",
                help="SQS queue URL for submitting tasks"
            )
            
            region = st.selectbox(
                "AWS Region",
                ["us-west-1", "us-west-2", "us-east-1", "us-east-2", "eu-west-1"],
                index=0
            )
        
        # Initialize AWS clients
        s3_client, sqs_client, error = get_aws_clients()
        
        if error:
            st.error(f"AWS Error: {error}")
        else:
            st.success("✅ AWS Connected")
        
        st.markdown("---")
        
        # Quick actions
        st.markdown("## 🚀 Quick Actions")
        
        if st.button("📤 Save Current as Preset", use_container_width=True):
            if not st.session_state.get('actions'):
                st.warning("No actions to save")
            elif not st.session_state.get('target_url'):
                st.warning("Please set a target URL")
            else:
                st.session_state.show_save_dialog = True
        
        # Save dialog
        if st.session_state.get('show_save_dialog'):
            preset_name = st.text_input("Preset Name", placeholder="My Preset")
            if st.button("💾 Save", use_container_width=True):
                if preset_name and s3_client and bucket_name:
                    preset_data = {
                        "url": st.session_state.target_url,
                        "actions": st.session_state.actions,
                        "config": {
                            "timeout": 30000,
                            "wait_until": "networkidle"
                        }
                    }
                    if save_preset_to_s3(s3_client, bucket_name, preset_name, preset_data):
                        st.success(f"✅ Saved: {preset_name}")
                        st.session_state.show_save_dialog = False
                        st.rerun()
                else:
                    st.error("Please enter a name and configure S3")
    
    # Main content - Tabs
    tab1, tab2, tab3 = st.tabs(["📝 Builder", "📚 Presets", "📊 JSON Preview"])
    
    with tab1:
        col1, col2 = st.columns([1, 1])
        
        with col1:
            render_website_preview()
        
        with col2:
            actions = render_action_builder()
            st.markdown("---")
            render_action_list(actions)
    
    with tab2:
        render_preset_manager(
            s3_client, 
            bucket_name if bucket_name else "default-bucket",
            sqs_client,
            queue_url if queue_url else ""
        )
    
    with tab3:
        render_json_preview()


if __name__ == "__main__":
    main()
