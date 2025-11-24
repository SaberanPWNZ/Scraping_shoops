from django.http import JsonResponse
from django.shortcuts import render


def index(request):
    return JsonResponse({"status": "ok", "message": "Wacon Scraping API is running"})


def health_check(request):
    return JsonResponse({"status": "healthy", "service": "wacon_scraping"})
