
from playwright.async_api import Request

ABORT_RESOURCE_TYPE= frozenset({'image','media','font'})

def abort_request(request:Request):
    return request.resource_type in ABORT_RESOURCE_TYPE