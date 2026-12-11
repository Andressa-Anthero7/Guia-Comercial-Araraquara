from pathlib import Path
from django.conf import settings
from django.http import JsonResponse
from django.db import connection
class MaintenanceGate:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        if (Path(settings.BASE_DIR) / '.database-migration').exists():
            with connection.cursor() as cursor: cursor.execute('SELECT 1')
            response = JsonResponse({'maintenance': True, 'database': connection.vendor}, status=503)
            response['Retry-After'] = '60'
            response['Cache-Control'] = 'no-store'
            return response
        return self.get_response(request)
