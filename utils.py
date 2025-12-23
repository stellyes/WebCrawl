"""
AWS Utilities for Web Crawler Task Manager
Handles S3, SQS, and Secrets Manager operations.
"""

import json
import uuid
import boto3
from datetime import datetime
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, asdict
from botocore.exceptions import ClientError
import logging

logger = logging.getLogger(__name__)


@dataclass
class CrawlAction:
    """Represents a single crawl action."""
    type: str
    xpath: Optional[str] = None
    value: Optional[str] = None
    state: Optional[str] = None
    attribute: Optional[str] = None
    name: Optional[str] = None
    multiple: bool = False
    full_page: bool = False
    wait_for_navigation: bool = False
    username_xpath: Optional[str] = None
    password_xpath: Optional[str] = None
    submit_xpath: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, excluding None values."""
        return {k: v for k, v in asdict(self).items() if v is not None and v != False}


@dataclass
class CrawlTask:
    """Represents a complete crawl task configuration."""
    url: str
    actions: List[CrawlAction]
    config: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.config is None:
            self.config = {
                "timeout": 30000,
                "wait_until": "networkidle",
                "viewport": {"width": 1440, "height": 900}
            }
        if self.metadata is None:
            self.metadata = {
                "created_at": datetime.now().isoformat(),
                "source": "streamlit-task-manager"
            }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format for JSON serialization."""
        return {
            "url": self.url,
            "actions": [a.to_dict() if isinstance(a, CrawlAction) else a for a in self.actions],
            "config": self.config,
            "metadata": self.metadata
        }


class S3PresetManager:
    """Manages preset storage in S3."""
    
    def __init__(self, bucket_name: str, region: str = 'us-west-1'):
        self.bucket_name = bucket_name
        self.s3_client = boto3.client('s3', region_name=region)
        self.prefix = 'presets/'
    
    def save_preset(self, name: str, task: CrawlTask) -> Optional[str]:
        """
        Save a preset to S3.
        
        Args:
            name: Human-readable preset name
            task: CrawlTask configuration
            
        Returns:
            S3 key if successful, None otherwise
        """
        try:
            key = f"{self.prefix}{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:8]}.json"
            
            preset_data = task.to_dict()
            preset_data['_name'] = name
            preset_data['_created_at'] = datetime.now().isoformat()
            preset_data['_s3_key'] = key
            
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=json.dumps(preset_data, indent=2),
                ContentType='application/json',
                Metadata={
                    'preset-name': name,
                    'created-at': datetime.now().isoformat()
                }
            )
            
            logger.info(f"Saved preset '{name}' to s3://{self.bucket_name}/{key}")
            return key
            
        except ClientError as e:
            logger.error(f"Failed to save preset: {e}")
            return None
    
    def list_presets(self) -> List[Dict[str, Any]]:
        """
        List all presets from S3.
        
        Returns:
            List of preset configurations
        """
        presets = []
        
        try:
            paginator = self.s3_client.get_paginator('list_objects_v2')
            
            for page in paginator.paginate(Bucket=self.bucket_name, Prefix=self.prefix):
                for obj in page.get('Contents', []):
                    if obj['Key'].endswith('.json'):
                        try:
                            response = self.s3_client.get_object(
                                Bucket=self.bucket_name,
                                Key=obj['Key']
                            )
                            preset_data = json.loads(response['Body'].read().decode('utf-8'))
                            preset_data['_s3_key'] = obj['Key']
                            preset_data['_last_modified'] = obj['LastModified'].isoformat()
                            presets.append(preset_data)
                        except (ClientError, json.JSONDecodeError) as e:
                            logger.warning(f"Failed to load preset {obj['Key']}: {e}")
                            
        except ClientError as e:
            logger.error(f"Failed to list presets: {e}")
            
        return sorted(presets, key=lambda x: x.get('_created_at', ''), reverse=True)
    
    def get_preset(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific preset by S3 key.
        
        Args:
            key: S3 object key
            
        Returns:
            Preset configuration or None
        """
        try:
            response = self.s3_client.get_object(Bucket=self.bucket_name, Key=key)
            return json.loads(response['Body'].read().decode('utf-8'))
        except ClientError as e:
            logger.error(f"Failed to get preset {key}: {e}")
            return None
    
    def delete_preset(self, key: str) -> bool:
        """
        Delete a preset from S3.
        
        Args:
            key: S3 object key
            
        Returns:
            True if successful
        """
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
            logger.info(f"Deleted preset: {key}")
            return True
        except ClientError as e:
            logger.error(f"Failed to delete preset {key}: {e}")
            return False


class SQSTaskQueue:
    """Manages task submission to SQS."""
    
    def __init__(self, queue_url: str, region: str = 'us-west-1'):
        self.queue_url = queue_url
        self.sqs_client = boto3.client('sqs', region_name=region)
    
    def submit_task(self, task: CrawlTask) -> Optional[Dict[str, str]]:
        """
        Submit a single task to SQS.
        
        Args:
            task: CrawlTask configuration
            
        Returns:
            Dict with task_id and message_id if successful
        """
        try:
            task_id = f"task-{uuid.uuid4().hex[:12]}"
            task_data = task.to_dict()
            task_data['task_id'] = task_id
            
            response = self.sqs_client.send_message(
                QueueUrl=self.queue_url,
                MessageBody=json.dumps(task_data),
                MessageAttributes={
                    'TaskId': {
                        'DataType': 'String',
                        'StringValue': task_id
                    },
                    'SubmittedAt': {
                        'DataType': 'String',
                        'StringValue': datetime.now().isoformat()
                    }
                }
            )
            
            logger.info(f"Submitted task {task_id} to queue")
            return {
                'task_id': task_id,
                'message_id': response['MessageId']
            }
            
        except ClientError as e:
            logger.error(f"Failed to submit task: {e}")
            return None
    
    def submit_tasks(self, tasks: List[CrawlTask]) -> Dict[str, List]:
        """
        Submit multiple tasks to SQS.
        
        Args:
            tasks: List of CrawlTask configurations
            
        Returns:
            Dict with 'queued' and 'failed' lists
        """
        results = {'queued': [], 'failed': []}
        
        for task in tasks:
            result = self.submit_task(task)
            if result:
                results['queued'].append(result)
            else:
                results['failed'].append({'url': task.url})
        
        return results
    
    def get_queue_attributes(self) -> Optional[Dict[str, str]]:
        """
        Get queue statistics.
        
        Returns:
            Queue attributes or None
        """
        try:
            response = self.sqs_client.get_queue_attributes(
                QueueUrl=self.queue_url,
                AttributeNames=[
                    'ApproximateNumberOfMessages',
                    'ApproximateNumberOfMessagesNotVisible',
                    'ApproximateNumberOfMessagesDelayed'
                ]
            )
            return response.get('Attributes', {})
        except ClientError as e:
            logger.error(f"Failed to get queue attributes: {e}")
            return None


class SecretsManager:
    """Manages credentials from AWS Secrets Manager."""
    
    def __init__(self, region: str = 'us-west-1'):
        self.client = boto3.client('secretsmanager', region_name=region)
    
    def get_credentials(self, secret_name: str) -> Optional[Dict[str, str]]:
        """
        Get credentials from Secrets Manager.
        
        Args:
            secret_name: Name or ARN of the secret
            
        Returns:
            Dict with credentials or None
        """
        try:
            response = self.client.get_secret_value(SecretId=secret_name)
            return json.loads(response['SecretString'])
        except ClientError as e:
            logger.error(f"Failed to get secret {secret_name}: {e}")
            return None
    
    def list_secrets(self, prefix: str = 'crawler/') -> List[str]:
        """
        List available secrets with given prefix.
        
        Args:
            prefix: Secret name prefix to filter
            
        Returns:
            List of secret names
        """
        secrets = []
        try:
            paginator = self.client.get_paginator('list_secrets')
            for page in paginator.paginate():
                for secret in page.get('SecretList', []):
                    if secret['Name'].startswith(prefix):
                        secrets.append(secret['Name'])
        except ClientError as e:
            logger.error(f"Failed to list secrets: {e}")
        return secrets


# XPath validation helper
def validate_xpath(xpath: str) -> bool:
    """
    Basic XPath syntax validation.
    
    Args:
        xpath: XPath expression to validate
        
    Returns:
        True if valid syntax
    """
    if not xpath:
        return False
    
    # Basic structure checks
    if not xpath.startswith('//') and not xpath.startswith('/') and not xpath.startswith('('):
        return False
    
    # Check for balanced brackets
    brackets = {'[': ']', '(': ')'}
    stack = []
    
    for char in xpath:
        if char in brackets:
            stack.append(brackets[char])
        elif char in brackets.values():
            if not stack or stack.pop() != char:
                return False
    
    return len(stack) == 0


# Action templates
ACTION_TEMPLATES = {
    "login_form": [
        {"type": "wait", "xpath": "//form", "state": "visible"},
        {"type": "login", "username_xpath": "//input[@type='email' or @name='email' or @id='email']",
         "password_xpath": "//input[@type='password']",
         "submit_xpath": "//button[@type='submit']"}
    ],
    "scroll_and_capture": [
        {"type": "wait", "xpath": "//body", "state": "visible"},
        {"type": "screenshot", "name": "page-full", "full_page": True}
    ],
    "extract_links": [
        {"type": "wait", "xpath": "//body", "state": "visible"},
        {"type": "extract", "xpath": "//a[@href]", "attribute": "href", 
         "name": "all_links", "multiple": True}
    ],
    "pagination_scrape": [
        {"type": "wait", "xpath": "//body", "state": "visible"},
        {"type": "extract", "xpath": "//div[contains(@class, 'item')]//h2",
         "attribute": "inner_text", "name": "titles", "multiple": True},
        {"type": "click", "xpath": "//a[contains(@class, 'next')]",
         "wait_for_navigation": True}
    ]
}
