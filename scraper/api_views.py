from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json


def index(request):
    return JsonResponse({"status": "ok", "message": "Wacon Scraping API is running"})


def health_check(request):
    return JsonResponse({"status": "healthy", "service": "wacon_scraping"})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_scraping_tasks(request):
    """API endpoint для роботи з задачами скрейпінгу"""
    if request.method == "GET":
        # Повертаємо список задач
        tasks = [
            {
                "id": 1,
                "name": "Example Task",
                "url": "https://example.com",
                "status": "completed",
                "created_at": "2024-01-01T00:00:00Z",
            }
        ]
        return JsonResponse({"tasks": tasks})

    elif request.method == "POST":
        # Створюємо нову задачу
        try:
            data = json.loads(request.body)
            name = data.get("name")
            url = data.get("url")

            if not name or not url:
                return JsonResponse({"error": "Name and URL are required"}, status=400)

            # Тут буде логіка створення задачі
            new_task = {
                "id": 2,
                "name": name,
                "url": url,
                "status": "pending",
                "created_at": "2024-01-01T00:00:00Z",
            }

            return JsonResponse({"task": new_task}, status=201)

        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)


@csrf_exempt
@require_http_methods(["GET"])
def api_task_detail(request, task_id):
    """API endpoint для отримання деталей задачі"""
    # Тут буде логіка отримання задачі по ID
    task = {
        "id": task_id,
        "name": f"Task {task_id}",
        "url": "https://example.com",
        "status": "completed",
        "created_at": "2024-01-01T00:00:00Z",
        "results": {"items_scraped": 100, "data": []},
    }
    return JsonResponse({"task": task})
