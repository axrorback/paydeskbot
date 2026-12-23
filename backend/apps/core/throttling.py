from rest_framework.throttling import AnonRateThrottle


class ClientAnonThrottle(AnonRateThrottle):
    """Autentifikatsiyasiz so'rovlar uchun IP bo'yicha umumiy chegara."""
