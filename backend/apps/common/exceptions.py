"""
Uniform API Exception Handler for BugTrack AI.
"""

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

def custom_exception_handler(exc, context):
    """
    Standardizes error responses to the shape:
    {
      "error": {
        "code": "ERROR_CODE",
        "message": "Human readable summary",
        "details": { ...field errors... }
      }
    }
    """
    response = exception_handler(exc, context)

    if response is not None:
        code = getattr(exc, 'default_code', 'API_ERROR').upper()
        details = response.data

        # Build consistent error structure
        custom_data = {
            'error': {
                'code': code,
                'message': str(exc) if not isinstance(details, dict) else 'Request validation or processing failed.',
                'details': details
            }
        }
        response.data = custom_data

    return response
