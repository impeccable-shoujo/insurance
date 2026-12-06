from core.exceptions import ApplicationError


class InsurancePlanNotFoundError(ApplicationError):
    status_code = 404
    code = "INSURANCE_PLAN_NOT_FOUND"
    message = "方案不存在或不属于当前用户"


class InsurancePlanItemNotFoundError(ApplicationError):
    status_code = 404
    code = "INSURANCE_PLAN_ITEM_NOT_FOUND"
    message = "方案项不存在或不属于该方案"
