class ApplicationError(Exception):
    status_code: int = 500
    code: str = "APPLICATION_ERROR"
    message: str = "服务器内部错误"

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class BadRequestError(ApplicationError):
    status_code = 400
    code = "BAD_REQUEST"
    message = "请求参数无效"


class UnauthorizedError(ApplicationError):
    status_code = 401
    code = "UNAUTHORIZED"
    message = "请先登录"


class InvalidTokenError(UnauthorizedError):
    code = "INVALID_TOKEN"
    message = "登录已失效，请重新登录"


class InvalidCredentialsError(UnauthorizedError):
    code = "INVALID_CREDENTIALS"
    message = "用户名或密码错误"


class UserConflictError(ApplicationError):
    status_code = 409
    code = "USER_CONFLICT"
    message = "用户名或邮箱已被注册"


class TooManyRequestsError(ApplicationError):
    status_code = 429
    code = "RATE_LIMITED"
    message = "登录尝试次数过多，请稍后再试"


class QuotaExceededError(TooManyRequestsError):
    """非登录场景的频率限制（注册、对话等）。"""

    code = "RATE_LIMITED"
    message = "请求过于频繁，请稍后再试"

