from core.exceptions import ApplicationError


class FeedbackMessageNotFoundError(ApplicationError):
    status_code = 404
    code = "FEEDBACK_MESSAGE_NOT_FOUND"
    message = "该回答不存在或不能评价"
