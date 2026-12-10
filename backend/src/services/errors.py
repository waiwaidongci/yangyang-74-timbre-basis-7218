class BusinessError(Exception):
    def __init__(self, message, status=422, code=None):
        super().__init__(message)
        self.status = status
        self.code = code
