"""
Custom DRF Pagination for BugTrack AI.
"""

from rest_framework.pagination import PageNumberPagination

class StandardResultsSetPagination(PageNumberPagination):
    """Standardized pagination class with client-configurable page sizes."""
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
