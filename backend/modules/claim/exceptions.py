from core.exceptions import ApplicationError


class PolicyNotFoundError(ApplicationError):
    status_code = 404
    code = "POLICY_NOT_FOUND"
    message = "保单不存在或不属于当前用户"


class PolicyNotActiveError(ApplicationError):
    status_code = 409
    code = "POLICY_NOT_ACTIVE"
    message = "该保单当前不可申请理赔"


class ClaimNotFoundError(ApplicationError):
    status_code = 404
    code = "CLAIM_NOT_FOUND"
    message = "理赔记录不存在或不属于当前用户"
