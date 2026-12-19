"""temp_email 模块测试"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from curl_cffi.requests.exceptions import HTTPError

from xiaobo_tool.temp_email import AsyncTempEmail, DEFAULT_BASE_URL, TempEmail


def _make_response(status_code: int = 200, json_data: dict | None = None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = {"Content-Type": "application/json"}
    resp.json.return_value = json_data if json_data is not None else {}
    resp.text = str(json_data)
    return resp


class TestTempEmail:
    @patch("xiaobo_tool.temp_email.get_session")
    def test_initial_state_and_context_manager(self, mock_get_session):
        mock_session = MagicMock()
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            assert client.base_url == DEFAULT_BASE_URL == "https://mail.ramlder.site"
            assert client.email is None
            assert client.expires_at is None

        mock_session.close.assert_called_once()

    @patch("xiaobo_tool.temp_email.get_session")
    def test_query_domains(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.return_value = _make_response(
            200,
            {"code": 200, "message": "成功", "data": {"domains": ["ramlder.site"]}},
        )
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            domains = client.query_domains()

        assert domains == ["ramlder.site"]
        mock_session.get.assert_called_once_with(
            "https://mail.ramlder.site/api/domains", params=None
        )

    @patch("xiaobo_tool.temp_email.get_session")
    def test_create_mailbox_random_updates_instance_state(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.return_value = _make_response(
            200,
            {
                "code": 200,
                "message": "成功",
                "data": {"email": "abc123@ramlder.site", "expires_at": 1797665857},
            },
        )
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            email = client.create_mailbox()
            assert email == "abc123@ramlder.site"
            assert client.email == "abc123@ramlder.site"
            assert client.expires_at == 1797665857

        mock_session.get.assert_called_once_with(
            "https://mail.ramlder.site/api/mailboxes/create", params=None
        )

    @patch("xiaobo_tool.temp_email.get_session")
    def test_create_mailbox_with_params_and_renew(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.side_effect = [
            _make_response(
                200,
                {
                    "code": 200,
                    "message": "成功",
                    "data": {"email": "custom@ramlder.site", "expires_at": 1797665900},
                },
            ),
            _make_response(
                200,
                {
                    "code": 200,
                    "message": "成功",
                    "data": {"email": "custom@ramlder.site", "expires_at": 1797666500},
                },
            ),
        ]
        mock_get_session.return_value = mock_session

        with TempEmail("https://mail.ramlder.site/") as client:
            email = client.create_mailbox(email="custom", domain="ramlder.site")
            assert email == "custom@ramlder.site"
            assert client.expires_at == 1797665900

            renewed_email = client.create_mailbox(email=client.email)
            assert renewed_email == "custom@ramlder.site"
            assert client.expires_at == 1797666500

        assert mock_session.get.call_count == 2
        mock_session.get.assert_any_call(
            "https://mail.ramlder.site/api/mailboxes/create",
            params={"email": "custom", "domain": "ramlder.site"},
        )
        mock_session.get.assert_any_call(
            "https://mail.ramlder.site/api/mailboxes/create",
            params={"email": "custom@ramlder.site"},
        )

    @patch("xiaobo_tool.temp_email.get_session")
    def test_get_latest_message_uses_current_email(self, mock_get_session):
        payload = {
            "message": {
                "id": 1,
                "sender": "noreply@example.com",
                "subject": "验证码",
                "text": "123456",
                "html": "<p>123456</p>",
                "received_at": "2026-12-19T07:30:00Z",
            },
            "is_read": False,
        }
        mock_session = MagicMock()
        mock_session.get.side_effect = [
            _make_response(
                200,
                {
                    "code": 200,
                    "message": "成功",
                    "data": {"email": "abc@ramlder.site", "expires_at": 1797665857},
                },
            ),
            _make_response(200, {"code": 200, "message": "成功", "data": payload}),
        ]
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            client.create_mailbox()
            result = client.get_latest_message()

        assert result == payload
        mock_session.get.assert_called_with(
            "https://mail.ramlder.site/api/messages/latest",
            params={"email": "abc@ramlder.site"},
        )

    @patch("xiaobo_tool.temp_email.get_session")
    def test_get_latest_message_before_create_raises(self, mock_get_session):
        mock_get_session.return_value = MagicMock()
        with TempEmail() as client:
            with pytest.raises(RuntimeError, match="请先调用 create_mailbox"):
                client.get_latest_message()

    @patch("xiaobo_tool.temp_email.get_session")
    def test_get_latest_message_blank_email_raises(self, mock_get_session):
        mock_get_session.return_value = MagicMock()
        with TempEmail() as client:
            with pytest.raises(ValueError, match="email 不能为空"):
                client.get_latest_message("   ")

    @patch("xiaobo_tool.temp_email.get_session")
    def test_http_404_raises_http_error(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.side_effect = [
            _make_response(
                200,
                {
                    "code": 200,
                    "message": "成功",
                    "data": {"email": "missing@ramlder.site", "expires_at": 1797665857},
                },
            ),
            _make_response(
                404, {"code": 404, "message": "邮箱不存在或已过期", "data": None}
            ),
        ]
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            client.create_mailbox()
            with pytest.raises(HTTPError, match="邮箱不存在或已过期"):
                client.get_latest_message()

    @patch("xiaobo_tool.temp_email.get_session")
    def test_http_422_raises_http_error(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.return_value = _make_response(
            422, {"code": 422, "message": "不支持该邮箱域名", "data": None}
        )
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            with pytest.raises(HTTPError, match="不支持该邮箱域名"):
                client.create_mailbox(domain="invalid.example")

    @patch("xiaobo_tool.temp_email.get_session")
    def test_business_error_code_raises_runtime_error(self, mock_get_session):
        mock_session = MagicMock()
        mock_session.get.return_value = _make_response(
            200, {"code": 500, "message": "服务异常", "data": None}
        )
        mock_get_session.return_value = mock_session

        with TempEmail() as client:
            with pytest.raises(RuntimeError, match="服务异常"):
                client.query_domains()


class TestAsyncTempEmail:
    @pytest.mark.asyncio
    @patch("xiaobo_tool.temp_email.get_async_session")
    async def test_query_domains(self, mock_get_async_session):
        mock_session = MagicMock()
        mock_session.get = AsyncMock(
            return_value=_make_response(
                200,
                {"code": 200, "message": "成功", "data": {"domains": ["ramlder.site"]}},
            )
        )
        mock_session.close = AsyncMock()
        mock_get_async_session.return_value = mock_session

        async with AsyncTempEmail() as client:
            assert client.email is None
            assert client.expires_at is None
            domains = await client.query_domains()

        assert domains == ["ramlder.site"]
        mock_session.get.assert_awaited_once_with(
            "https://mail.ramlder.site/api/domains", params=None
        )
        mock_session.close.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("xiaobo_tool.temp_email.get_async_session")
    async def test_create_mailbox_and_get_latest_message(self, mock_get_async_session):
        mock_session = MagicMock()
        mock_session.get = AsyncMock(
            side_effect=[
                _make_response(
                    200,
                    {
                        "code": 200,
                        "message": "成功",
                        "data": {"email": "async@ramlder.site", "expires_at": 1797666000},
                    },
                ),
                _make_response(
                    200,
                    {
                        "code": 200,
                        "message": "成功",
                        "data": {"message": None, "is_read": None},
                    },
                ),
            ]
        )
        mock_session.close = AsyncMock()
        mock_get_async_session.return_value = mock_session

        async with AsyncTempEmail() as client:
            email = await client.create_mailbox(email="async")
            assert email == "async@ramlder.site"
            assert client.email == "async@ramlder.site"
            assert client.expires_at == 1797666000

            result = await client.get_latest_message()
            assert result == {"message": None, "is_read": None}

        assert mock_session.get.await_count == 2
        mock_session.get.assert_any_await(
            "https://mail.ramlder.site/api/mailboxes/create",
            params={"email": "async"},
        )
        mock_session.get.assert_any_await(
            "https://mail.ramlder.site/api/messages/latest",
            params={"email": "async@ramlder.site"},
        )

    @pytest.mark.asyncio
    @patch("xiaobo_tool.temp_email.get_async_session")
    async def test_get_latest_message_before_create_raises(self, mock_get_async_session):
        mock_session = MagicMock()
        mock_session.close = AsyncMock()
        mock_get_async_session.return_value = mock_session

        async with AsyncTempEmail() as client:
            with pytest.raises(RuntimeError, match="请先调用 create_mailbox"):
                await client.get_latest_message()

    @pytest.mark.asyncio
    @patch("xiaobo_tool.temp_email.get_async_session")
    async def test_get_latest_message_error(self, mock_get_async_session):
        mock_session = MagicMock()
        mock_session.get = AsyncMock(
            side_effect=[
                _make_response(
                    200,
                    {
                        "code": 200,
                        "message": "成功",
                        "data": {"email": "missing@ramlder.site", "expires_at": 1797666000},
                    },
                ),
                _make_response(
                    404, {"code": 404, "message": "邮箱不存在或已过期", "data": None}
                ),
            ]
        )
        mock_session.close = AsyncMock()
        mock_get_async_session.return_value = mock_session

        async with AsyncTempEmail() as client:
            await client.create_mailbox()
            with pytest.raises(HTTPError, match="邮箱不存在或已过期"):
                await client.get_latest_message()
