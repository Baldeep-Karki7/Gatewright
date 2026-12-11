class ProviderError(Exception):
    #default retry = False
    retryable = False

    def __init__(self, detail, status = None, retry_after = None):
        super().__init__(detail)
        self.detail = detail
        self.status = status
        self.retry_after = retry_after


#each error class inherits from ProviderError
class AuthError(ProviderError):
    pass

class QuotaExceeded(ProviderError):
    #per day limit exceeded
    pass

#rate of reuqests per min exceeded
#retryable
class RateLimited(ProviderError):
    retryable = True

#a very long conversation history
#400 in groq
class ContextTooLong(ProviderError):
    pass

# a single request bigger than the account or tier allows
#413 in groq
class RequestTooLarge(ProviderError):
    pass

#a model is not found
class ModelNotFound(ProviderError):
    #404 error
    pass

class BadRequest(ProviderError):
    #any other 400
    pass

class ServerError(ProviderError):
    #5xx error, 408 error, "overloaded"
    pass

class NetworkError(ProviderError):
    pass

class UnknownProviderError(ProviderError):
    #anything error
    pass