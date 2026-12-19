from typing import TYPE_CHECKING, Optional

from xiaobo_tool.utils import get_async_session, get_session, raise_response_error

if TYPE_CHECKING:
    from curl_cffi import Response

DEFAULT_BASE_URL = "https://mail.ramlder.site"


class _TempEmailBase:
    """TempEmail 和 AsyncTempEmail 的共享基类，包含状态维护、参数构建与响应解析逻辑。"""

    def __init__(self, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip('/')
        self._email: Optional[str] = None
        self._expires_at: Optional[int] = None

    @property
    def email(self) -> Optional[str]:
        """当前维护的临时邮箱地址。"""
        return self._email

    @property
    def expires_at(self) -> Optional[int]:
        """当前临时邮箱的过期时间戳（秒）。"""
        return self._expires_at

    def _build_url(self, path: str) -> str:
        return f"{self.base_url}/api/{path.lstrip('/')}"

    @staticmethod
    def _parse_response(resp: 'Response', path: str) -> dict:
        if resp.status_code != 200:
            raise_response_error(f"临时邮箱/{path}", resp)
        result = resp.json()
        if result.get("code") != 200:
            raise RuntimeError(f"临时邮箱/{path}: {result.get('message', result)}")
        return result.get("data")

    @staticmethod
    def _build_create_mailbox_params(
            email: Optional[str] = None,
            domain: Optional[str] = None
    ) -> Optional[dict]:
        params = {}
        if email:
            params["email"] = email
        if domain:
            params["domain"] = domain
        return params or None

    def _build_latest_message_params(self, email: Optional[str] = None) -> dict:
        target_email = self._email if email is None else email
        if target_email is None:
            raise RuntimeError("当前未创建临时邮箱，请先调用 create_mailbox()。")
        if not target_email.strip():
            raise ValueError("email 不能为空。")
        return {"email": target_email}

    @staticmethod
    def _parse_domains(data: dict) -> list[str]:
        return data["domains"]

    def _save_mailbox(self, data: dict) -> str:
        self._email = data["email"]
        self._expires_at = data["expires_at"]
        return self._email


class TempEmail(_TempEmailBase):
    """临时邮箱客户端（同步），对接 Briefbox 临时邮箱 API。"""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, proxy: Optional[str] = None):
        super().__init__(base_url)
        self.session = get_session(proxy)

    def __enter__(self) -> 'TempEmail':
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self) -> None:
        """关闭 HTTP 会话。"""
        self.session.close()

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        """发送 GET 请求并返回响应 data 字段。"""
        resp = self.session.get(self._build_url(path), params=params)
        return self._parse_response(resp, path)

    def query_domains(self) -> list[str]:
        """
        查询支持的邮箱域名列表。

        :return: 域名字符串列表。
        """
        data = self._get("domains")
        return self._parse_domains(data)

    def create_mailbox(
            self,
            email: Optional[str] = None,
            domain: Optional[str] = None
    ) -> str:
        """
        创建临时邮箱或将有效期重置为十分钟，并更新实例当前的 email 和 expires_at。

        不传参数时随机生成地址。重复请求同一地址会续期，请勿预取或缓存。

        :param email: 用户名或完整邮箱，留空时随机生成。
        :param domain: 可用域名，留空时使用邮箱中的域名或随机选择。
        :return: 完整邮箱地址。
        """
        params = self._build_create_mailbox_params(email=email, domain=domain)
        data = self._get("mailboxes/create", params)
        return self._save_mailbox(data)

    def get_latest_message(self, email: Optional[str] = None) -> dict:
        """
        获取有效期内最新一封邮件并标为已读。

        默认使用实例当前维护的 email（无需传入参数）。
        返回字典包含 ``message`` 和 ``is_read`` 两个字段：
        ``is_read`` 为获取前的已读状态（首次为 False，重复为 True）；
        暂无邮件时 ``message`` 和 ``is_read`` 均为 None。

        :param email: 可选，指定要查询的完整邮箱地址；默认使用当前实例的 email。
        :return: 最新邮件结果字典 ``{"message": dict | None, "is_read": bool | None}``。
        """
        params = self._build_latest_message_params(email)
        return self._get("messages/latest", params)


class AsyncTempEmail(_TempEmailBase):
    """临时邮箱客户端（异步），对接 Briefbox 临时邮箱 API。"""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, proxy: Optional[str] = None):
        super().__init__(base_url)
        self.session = get_async_session(proxy)

    async def __aenter__(self) -> 'AsyncTempEmail':
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def close(self) -> None:
        """关闭异步 HTTP 会话。"""
        await self.session.close()

    async def _get(self, path: str, params: Optional[dict] = None) -> dict:
        """发送 GET 请求并返回响应 data 字段。"""
        resp = await self.session.get(self._build_url(path), params=params)
        return self._parse_response(resp, path)

    async def query_domains(self) -> list[str]:
        """
        查询支持的邮箱域名列表。

        :return: 域名字符串列表。
        """
        data = await self._get("domains")
        return self._parse_domains(data)

    async def create_mailbox(
            self,
            email: Optional[str] = None,
            domain: Optional[str] = None
    ) -> str:
        """
        创建临时邮箱或将有效期重置为十分钟，并更新实例当前的 email 和 expires_at。

        不传参数时随机生成地址。重复请求同一地址会续期，请勿预取或缓存。

        :param email: 用户名或完整邮箱，留空时随机生成。
        :param domain: 可用域名，留空时使用邮箱中的域名或随机选择。
        :return: 完整邮箱地址。
        """
        params = self._build_create_mailbox_params(email=email, domain=domain)
        data = await self._get("mailboxes/create", params)
        return self._save_mailbox(data)

    async def get_latest_message(self, email: Optional[str] = None) -> dict:
        """
        获取有效期内最新一封邮件并标为已读。

        默认使用实例当前维护的 email（无需传入参数）。
        返回字典包含 ``message`` 和 ``is_read`` 两个字段：
        ``is_read`` 为获取前的已读状态（首次为 False，重复为 True）；
        暂无邮件时 ``message`` 和 ``is_read`` 均为 None。

        :param email: 可选，指定要查询的完整邮箱地址；默认使用当前实例的 email。
        :return: 最新邮件结果字典 ``{"message": dict | None, "is_read": bool | None}``。
        """
        params = self._build_latest_message_params(email)
        return await self._get("messages/latest", params)
