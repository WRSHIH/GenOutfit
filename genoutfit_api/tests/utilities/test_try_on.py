import pytest
from unittest.mock import patch, MagicMock, mock_open
import os
import requests
from genoutfit_api.utilities.try_on import VirtualTryOn
from genoutfit_api.utilities.config import settings

# As the test file is in a sibling directory to the code, use a relative import.

class TestVirtualTryOn:
    def test_initialization(self):
        """Test that the class initializes correctly and raises errors for invalid keys."""
        service = VirtualTryOn(access_key="key", secret_key="secret")
        assert service._access_key == "key"
        assert service._secret_key == "secret"
        assert service._token is None
        assert service._token_generated_time == 0

        with pytest.raises(ValueError, match="ACCESS_KEY 和 SECRET_KEY 皆不可為空。"):
            VirtualTryOn(access_key="", secret_key="secret")
        with pytest.raises(ValueError, match="ACCESS_KEY 和 SECRET_KEY 皆不可為空。"):
            VirtualTryOn(access_key="key", secret_key="")

    @patch('jose.jwt.encode')
    @patch('time.time', return_value=1000)
    def test_get_auth_header_new_token(self, mock_time, mock_jwt_encode, try_on_service):
        """Test that a new token is generated on the first call."""
        mock_jwt_encode.return_value = "new_token"
        
        header = try_on_service._get_auth_header()
        
        assert header == {"Authorization": "Bearer new_token", "Content-Type": "application/json"}
        mock_jwt_encode.assert_called_once()
        assert try_on_service._token == "new_token"
        assert try_on_service._token_generated_time == 1000

    @patch('jose.jwt.encode')
    @patch('time.time')
    def test_get_auth_header_reuse_token(self, mock_time, mock_jwt_encode, try_on_service):
        """Test that an existing, non-expired token is reused."""
        mock_time.return_value = 1000
        mock_jwt_encode.return_value = "token_1"
        
        # First call generates token
        try_on_service._get_auth_header()
        mock_jwt_encode.assert_called_once()
        
        # Second call should reuse the token
        mock_time.return_value = 1050 # 50 seconds later, not expired
        header = try_on_service._get_auth_header()
        
        assert header['Authorization'] == "Bearer token_1"
        mock_jwt_encode.assert_called_once() # Should not be called again

    @patch('jose.jwt.encode')
    @patch('time.time')
    def test_get_auth_header_token_refresh(self, mock_time, mock_jwt_encode, try_on_service):
        """Test that the token is refreshed when it's about to expire."""
        # Initial token generation
        mock_time.return_value = 1000
        mock_jwt_encode.return_value = "token_1"
        try_on_service._get_auth_header()
        assert try_on_service._token == "token_1"
        mock_jwt_encode.assert_called_once()

        # Time moves forward, close to expiration
        mock_time.return_value = 1000 + try_on_service.TOKEN_EXPIRATION_SECONDS - 30 # 30s before expiry
        mock_jwt_encode.return_value = "refreshed_token"
        header = try_on_service._get_auth_header()

        assert header['Authorization'] == "Bearer refreshed_token"
        assert mock_jwt_encode.call_count == 2 # Called again to refresh

    def test_image_to_base64(self):
        """Test image to base64 conversion."""
        m = mock_open(read_data=b'imagedata')
        with patch('builtins.open', m):
            result = VirtualTryOn._image_to_base64('fake/path.png')
            assert result == 'aW1hZ2VkYXRh' # base64 for 'imagedata'
        
        m.side_effect = FileNotFoundError
        with patch('builtins.open', m):
            result = VirtualTryOn._image_to_base64('not/found.png')
            assert result is None

    @patch('requests.get')
    @patch('time.sleep', return_value=None) # Avoid actual sleeping
    def test_poll_task_status_success(self, mock_sleep, mock_get, try_on_service):
        """Test polling for a successful task."""
        mock_response_pending = MagicMock()
        mock_response_pending.json.return_value = {'data': {'task_status': 'PENDING'}}
        
        mock_response_success = MagicMock()
        success_payload = {'data': {'task_status': 'SUCCESS', 'task_result': 'done'}}
        mock_response_success.json.return_value = success_payload
        
        mock_get.side_effect = [mock_response_pending, mock_response_success]
        
        result = try_on_service._poll_task_status("task_123")
        
        assert result == success_payload
        assert mock_get.call_count == 2
        mock_sleep.assert_called_once()

    @patch('requests.get')
    def test_poll_task_status_failed(self, mock_get, try_on_service):
        """Test polling for a failed task."""
        mock_response_failed = MagicMock()
        mock_response_failed.json.return_value = {'data': {'task_status': 'FAILED'}}
        mock_get.return_value = mock_response_failed
        
        result = try_on_service._poll_task_status("task_123")
        
        assert result is None
        mock_get.assert_called_once()

    @patch('time.time')
    @patch('requests.get')
    @patch('time.sleep', return_value=None)
    def test_poll_task_status_timeout(self, mock_sleep, mock_get, mock_time, try_on_service):
        """Test polling timeout."""
        mock_response_pending = MagicMock()
        mock_response_pending.json.return_value = {'data': {'task_status': 'PENDING'}}
        mock_get.return_value = mock_response_pending
        
        # Simulate time passing to trigger timeout
        start_time = 1000.0
        # The first value is for start_time, the second is for the first loop check, 
        # the third will cause the timeout.
        mock_time.side_effect = [
            start_time, 
            start_time + 10, 
            start_time + try_on_service.POLL_TIMEOUT_SECONDS + 1
        ]
        
        result = try_on_service._poll_task_status("task_123")
        
        assert result is None
        # Check that the loop ran at least once before timeout
        mock_sleep.assert_called_once()

    @patch('jose.jwt.encode', return_value="mock_token")
    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._poll_task_status')
    @patch('requests.post')
    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._image_to_base64')
    def test_execute_successful_flow(self, mock_b64, mock_post, mock_poll, mock_jwt_encode, try_on_service):
        """Test the full execute method flow for a successful case."""
        mock_b64.return_value = "base64_string"
        
        mock_post_response = MagicMock()
        mock_post_response.json.return_value = {'data': {'task_id': 'task_123'}}
        mock_post.return_value = mock_post_response
        
        mock_poll.return_value = {
            'data': {
                'task_result': {
                    'images': [{'url': 'http://example.com/image.png'}]
                }
            }
        }
        
        result = try_on_service.execute("human.png", "cloth.png", "top")
        print(result)  # For debugging purposes
        
        assert result == 'http://example.com/image.png'
        mock_b64.assert_any_call("human.png")
        mock_b64.assert_any_call("cloth.png")
        mock_post.assert_called_once()
        mock_poll.assert_called_once_with('task_123')

    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._image_to_base64', return_value=None)
    def test_execute_image_conversion_failure(self, mock_b64, try_on_service):
        """Test execute method when image conversion fails."""
        result = try_on_service.execute("human.png", "cloth.png")
        assert result is None

    @patch('jose.jwt.encode', return_value="mock_token")
    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._image_to_base64', return_value="base64_string")
    @patch('requests.post')
    def test_execute_task_creation_failure(self, mock_post, mock_b64, mock_jwt, try_on_service):
        """Test execute method when the initial POST request fails."""
        mock_post.side_effect = requests.exceptions.HTTPError("API Error")
        result = try_on_service.execute("human.png", "cloth.png")
        assert result is None

    @patch('jose.jwt.encode', return_value="mock_token")
    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._poll_task_status', return_value=None)
    @patch('requests.post')
    @patch('genoutfit_api.utilities.try_on.VirtualTryOn._image_to_base64', return_value="base64_string")
    def test_execute_polling_failure(self, mock_b64, mock_post, mock_poll, mock_jwt_encode, try_on_service):
        """Test execute method when task polling fails or times out."""
        mock_post_response = MagicMock()
        mock_post_response.json.return_value = {'data': {'task_id': 'task_123'}}
        mock_post.return_value = mock_post_response
        
        result = try_on_service.execute("human.png", "cloth.png")
        assert result is None
        mock_poll.assert_called_once_with('task_123')

    def test_execute_integration(self):
        """
        Run a real integration test for the execute method.

        This test requires:
        - Valid ACCESS_KEY and SECRET_KEY in environment variables.
        - Accessible human.png and cloth.png test images.
        """
        #access_key = settings.ACCESS_KEY
        #secret_key = settings.SECRET_KEY
        access_key = "AeFCB9EfBbYHAdNBTH8eQyKtyQYD8JP8"
        secret_key = "NMDyRRRYEPg9gMQrDFNL3HDdhPNLpebr"

        if not access_key or not secret_key:
            pytest.skip("ACCESS_KEY and SECRET_KEY must be set as environment variables to run this test.")
            
        print("Current working directory:", os.getcwd())
        base_dir = os.path.join(os.getcwd(), "genoutfit_api", "tests", "data")
        human_image_path = os.path.join(base_dir, "person.png")
        cloth_image_path = os.path.join(base_dir, "pants.jpg")

        if not os.path.exists(human_image_path) or not os.path.exists(cloth_image_path):
            print(f"Test images not found: {human_image_path}, {cloth_image_path}")
            pytest.skip("Test images human.png and cloth.png must exist in the specified paths.")

        try_on_service = VirtualTryOn(access_key=access_key, secret_key=secret_key)
        result = try_on_service.execute(human_image_path, cloth_image_path, "top")

        assert result is not None, "Execute method should return a URL or None on failure."
        if result:
            print(f"Result URL: {result}")
        else:
            print("Execute method failed to return a URL.")

    def test_post_try_on_task_integration(self):
            """
            Run a real integration test for the execute method.

            This test requires:
            - Valid ACCESS_KEY and SECRET_KEY in environment variables.
            - Accessible human.png and cloth.png test images.
            """
            #access_key = settings.ACCESS_KEY
            #secret_key = settings.SECRET_KEY
            access_key = "AeFCB9EfBbYHAdNBTH8eQyKtyQYD8JP8"
            secret_key = "NMDyRRRYEPg9gMQrDFNL3HDdhPNLpebr"

            if not access_key or not secret_key:
                pytest.skip("ACCESS_KEY and SECRET_KEY must be set as environment variables to run this test.")
                
            print("Current working directory:", os.getcwd())
            base_dir = os.path.join(os.getcwd(), "genoutfit_api", "tests", "data")
            human_image_path = os.path.join(base_dir, "person.png")
            cloth_image_path = os.path.join(base_dir, "pants.jpg")

            if not os.path.exists(human_image_path) or not os.path.exists(cloth_image_path):
                print(f"Test images not found: {human_image_path}, {cloth_image_path}")
                pytest.skip("Test images human.png and cloth.png must exist in the specified paths.")

            try_on_service = VirtualTryOn(access_key=access_key, secret_key=secret_key)
            result = try_on_service.post_try_on_task(human_image_path, cloth_image_path)

            assert result is not None, "Post try on task method should return a URL or None on failure."
            if result:
                print(f"Result URL: {result}")
            else:
                print("Execute method failed to return a URL.")

@pytest.fixture
def try_on_service():
    """Provides a VirtualTryOn instance for testing."""
    return VirtualTryOn(access_key="test_access_key", secret_key="test_secret_key")