"""
SFTPGo REST API client for managing SFTP users and virtual folders.
Uses SFTPGo API v2 for integration.
"""

import requests
import logging
from typing import Dict, List, Optional, Any
from requests.auth import HTTPBasicAuth
from urllib.parse import urljoin
import time

from config import config

logger = logging.getLogger(__name__)


class SFTPGoClientError(Exception):
    """Custom exception for SFTPGo client errors."""
    pass


class SFTPGoClient:
    """
    Client for interacting with SFTPGo REST API v2.
    Handles user management, virtual folders, and file operations.
    """

    def __init__(self, base_url=None, api_key=None, admin_user=None, admin_password=None):
        """
        Initialize the SFTPGo client.
        
        Args:
            base_url: SFTPGo API base URL
            api_key: API key for authentication
            admin_user: Admin username for basic auth
            admin_password: Admin password for basic auth
        """
        self.base_url = base_url or config.SFTPGO_BASE_URL
        self.api_key = api_key or config.SFTPGO_API_KEY
        self.admin_user = admin_user or config.SFTPGO_ADMIN_USER
        self.admin_password = admin_password or config.SFTPGO_ADMIN_PASSWORD
        self.session = requests.Session()
        
        # Set up authentication
        if self.api_key:
            self.session.headers.update({'X-SFTPGo-API-Key': self.api_key})
        else:
            self.session.auth = HTTPBasicAuth(self.admin_user, self.admin_password)
        
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })

    def _request(self, method: str, endpoint: str, data: Dict = None, 
                 files: Dict = None, timeout: int = 30) -> Dict:
        """
        Make an HTTP request to SFTPGo API.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE, PATCH)
            endpoint: API endpoint
            data: Request body data
            files: Files to upload
            timeout: Request timeout in seconds
        
        Returns:
            Response data as dictionary
        
        Raises:
            SFTPGoClientError: If the request fails
        """
        url = urljoin(self.base_url, endpoint)
        
        try:
            logger.debug(f"SFTPGo API Request: {method} {url}")
            
            if files:
                response = self.session.request(
                    method, url, data=data, files=files, timeout=timeout
                )
            else:
                response = self.session.request(
                    method, url, json=data, timeout=timeout
                )
            
            response.raise_for_status()
            
            # Some endpoints return empty responses
            if response.status_code == 204:
                return {'status': 'success'}
            
            return response.json()
            
        except requests.exceptions.Timeout:
            raise SFTPGoClientError(f"Request timeout: {endpoint}")
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP error {response.status_code}: {response.text}"
            logger.error(error_msg)
            raise SFTPGoClientError(error_msg)
        except requests.exceptions.RequestException as e:
            raise SFTPGoClientError(f"Request failed: {str(e)}")

    # User Management Methods

    def create_user(self, username: str, password: str, 
                    virtual_folders: List[Dict] = None,
                    permissions: List[str] = None,
                    additional_settings: Dict = None) -> Dict:
        """
        Create a new SFTPGo user.
        
        Args:
            username: SFTP username
            password: SFTP password
            virtual_folders: List of virtual folder configurations
            permissions: List of permissions (e.g., ['*', '!delete'])
            additional_settings: Additional user settings
        
        Returns:
            Created user data
        
        Raises:
            SFTPGoClientError: If user creation fails
        """
        user_data = {
            'username': username,
            'password': password,
            'status': 1,  # Active
            'permissions': permissions or ['*'],
            'virtual_folders': virtual_folders or [],
            'home_dir': f'/var/lib/sftpgo/data/{username}',
            'uid': 1000,
            'gid': 1000,
            'max_size': 0,  # Unlimited
            'upload_bandwidth': 0,
            'download_bandwidth': 0,
        }
        
        # Add any additional settings
        if additional_settings:
            user_data.update(additional_settings)
        
        try:
            result = self._request('POST', '/users', data=user_data)
            logger.info(f"Created SFTPGo user: {username}")
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to create user {username}: {e}")
            raise

    def get_user(self, username: str) -> Optional[Dict]:
        """
        Get user by username.
        
        Args:
            username: SFTP username
        
        Returns:
            User data or None if not found
        """
        try:
            result = self._request('GET', f'/users/{username}')
            return result
        except SFTPGoClientError as e:
            if '404' in str(e):
                return None
            raise

    def update_user(self, username: str, user_data: Dict) -> Dict:
        """
        Update an existing user.
        
        Args:
            username: SFTP username
            user_data: Updated user data
        
        Returns:
            Updated user data
        """
        try:
            result = self._request('PUT', f'/users/{username}', data=user_data)
            logger.info(f"Updated SFTPGo user: {username}")
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to update user {username}: {e}")
            raise

    def delete_user(self, username: str) -> bool:
        """
        Delete a user.
        
        Args:
            username: SFTP username
        
        Returns:
            True if deleted successfully
        """
        try:
            self._request('DELETE', f'/users/{username}')
            logger.info(f"Deleted SFTPGo user: {username}")
            return True
        except SFTPGoClientError as e:
            logger.error(f"Failed to delete user {username}: {e}")
            raise

    def deactivate_user(self, username: str) -> Dict:
        """
        Deactivate a user (set status to 0).
        
        Args:
            username: SFTP username
        
        Returns:
            Updated user data
        """
        return self.update_user(username, {'status': 0})

    def reactivate_user(self, username: str) -> Dict:
        """
        Reactivate a user (set status to 1).
        
        Args:
            username: SFTP username
        
        Returns:
            Updated user data
        """
        return self.update_user(username, {'status': 1})

    def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict]:
        """
        List all users.
        
        Args:
            limit: Maximum number of users to return
            offset: Offset for pagination
        
        Returns:
            List of user data
        """
        try:
            result = self._request('GET', f'/users?limit={limit}&offset={offset}')
            return result.get('users', [])
        except SFTPGoClientError as e:
            logger.error(f"Failed to list users: {e}")
            raise

    def add_virtual_folder(self, username: str, folder_path: str, 
                           virtual_path: str = None) -> Dict:
        """
        Add a virtual folder to a user.
        
        Args:
            username: SFTP username
            folder_path: Physical path on the server
            virtual_path: Virtual path as seen by the user
        
        Returns:
            Updated user data
        """
        user = self.get_user(username)
        if not user:
            raise SFTPGoClientError(f"User not found: {username}")
        
        new_folder = {
            'name': virtual_path or folder_path,
            'path': folder_path,
            'permissions': ['*'],
            'uid': 1000,
            'gid': 1000
        }
        
        folders = user.get('virtual_folders', [])
        folders.append(new_folder)
        
        return self.update_user(username, {'virtual_folders': folders})

    # Folder Management Methods

    def create_folder(self, folder_name: str, path: str) -> Dict:
        """
        Create a virtual folder.
        
        Args:
            folder_name: Name of the folder
            path: Physical path
        
        Returns:
            Created folder data
        """
        folder_data = {
            'name': folder_name,
            'path': path,
            'used_as_virtual_folder_for': []
        }
        
        try:
            result = self._request('POST', '/folders', data=folder_data)
            logger.info(f"Created virtual folder: {folder_name}")
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to create folder: {e}")
            raise

    def list_folders(self) -> List[Dict]:
        """
        List all virtual folders.
        
        Returns:
            List of folder data
        """
        try:
            result = self._request('GET', '/folders')
            return result.get('folders', [])
        except SFTPGoClientError as e:
            logger.error(f"Failed to list folders: {e}")
            raise

    # File Operations Methods

    def upload_file(self, username: str, path: str, content: bytes, 
                    overwrite: bool = True) -> Dict:
        """
        Upload a file to a user's virtual folder.
        
        Args:
            username: SFTP username
            path: Virtual path of the file
            content: File content as bytes
            overwrite: Whether to overwrite existing file
        
        Returns:
            Upload result
        """
        # Create directory if needed
        self._request('MKCOL', f'/files/{username}/{path.rsplit("/", 1)[0]}')
        
        files = {
            'file': (path.split('/')[-1], content, 'application/octet-stream')
        }
        
        params = {'overwrite': str(overwrite).lower()}
        
        try:
            result = self._request(
                'POST', 
                f'/files/{username}/{path}',
                data=params,
                files=files
            )
            logger.info(f"Uploaded file: {path} for user {username}")
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to upload file: {e}")
            raise

    def download_file(self, username: str, path: str) -> bytes:
        """
        Download a file from a user's virtual folder.
        
        Args:
            username: SFTP username
            path: Virtual path of the file
        
        Returns:
            File content as bytes
        """
        url = urljoin(self.base_url, f'/files/{username}/{path}')
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            logger.info(f"Downloaded file: {path} for user {username}")
            return response.content
        except requests.exceptions.RequestException as e:
            raise SFTPGoClientError(f"Failed to download file: {e}")

    def list_files(self, username: str, path: str = '/') -> List[Dict]:
        """
        List files in a user's virtual folder.
        
        Args:
            username: SFTP username
            path: Virtual path to list
        
        Returns:
            List of file/directory information
        """
        try:
            result = self._request('PROPFIND', f'/files/{username}{path}')
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to list files: {e}")
            raise

    def delete_file(self, username: str, path: str) -> bool:
        """
        Delete a file from a user's virtual folder.
        
        Args:
            username: SFTP username
            path: Virtual path of the file
        
        Returns:
            True if deleted successfully
        """
        try:
            self._request('DELETE', f'/files/{username}/{path}')
            logger.info(f"Deleted file: {path} for user {username}")
            return True
        except SFTPGoClientError as e:
            logger.error(f"Failed to delete file: {e}")
            raise

    # Webhook Configuration Methods

    def get_webhooks(self) -> List[Dict]:
        """
        Get list of configured webhooks.
        
        Returns:
            List of webhook configurations
        """
        try:
            result = self._request('GET', '/webhooks')
            return result.get('webhooks', [])
        except SFTPGoClientError as e:
            logger.error(f"Failed to get webhooks: {e}")
            raise

    def create_webhook(self, name: str, endpoint: str, 
                       events: List[str] = None) -> Dict:
        """
        Create a new webhook.
        
        Args:
            name: Webhook name
            endpoint: Webhook URL
            events: List of events to subscribe to
        
        Returns:
            Created webhook data
        """
        webhook_data = {
            'name': name,
            'endpoint': endpoint,
            'events': events or ['file.uploaded', 'file.deleted', 'user.added'],
            'skip_tls_verify': False,
            'active': True
        }
        
        try:
            result = self._request('POST', '/webhooks', data=webhook_data)
            logger.info(f"Created webhook: {name}")
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to create webhook: {e}")
            raise

    def delete_webhook(self, webhook_id: int) -> bool:
        """
        Delete a webhook.
        
        Args:
            webhook_id: Webhook ID
        
        Returns:
            True if deleted successfully
        """
        try:
            self._request('DELETE', f'/webhooks/{webhook_id}')
            logger.info(f"Deleted webhook: {webhook_id}")
            return True
        except SFTPGoClientError as e:
            logger.error(f"Failed to delete webhook: {e}")
            raise

    # Health Check

    def health_check(self) -> bool:
        """
        Check if SFTPGo is running and accessible.
        
        Returns:
            True if healthy
        """
        try:
            self._request('GET', '/status')
            return True
        except SFTPGoClientError:
            return False

    # Quota and Usage Methods

    def get_user_quota(self, username: str) -> Dict:
        """
        Get quota usage for a user.
        
        Args:
            username: SFTP username
        
        Returns:
            Quota information
        """
        try:
            result = self._request('GET', f'/users/{username}/quota')
            return result
        except SFTPGoClientError as e:
            logger.error(f"Failed to get user quota: {e}")
            raise


# Global client instance
_sftpgo_client = None


def get_sftpgo_client() -> SFTPGoClient:
    """
    Get the global SFTPGo client instance.
    
    Returns:
        SFTPGoClient instance
    """
    global _sftpgo_client
    if _sftpgo_client is None:
        _sftpgo_client = SFTPGoClient()
    return _sftpgo_client


def reset_sftpgo_client():
    """Reset the global client instance."""
    global _sftpgo_client
    _sftpgo_client = None
