import os
import jwt
from functools import wraps
from django.http import JsonResponse

def is_auth(view_func):
    """
    Decorator that verifies the JWT token stored in the 'token' cookie,
    similar to Express's isAuth middleware.
    Attaches the verified `user_id` directly to the request object.
    """
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        token = request.COOKIES.get("token")
        if not token:
            return JsonResponse({"message": "user doesn't have token"}, status=400)
            
        try:
            # Decode the token
            jwt_secret = os.getenv("JWT_SECRET", "django-insecure-fallback-secret-key-12345")
            payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
            
            user_id = payload.get("userId")
            if not user_id:
                return JsonResponse({"message": "user doesn't have valid token"}, status=400)
                
            # Attach user_id to the request
            request.user_id = int(user_id)
            
        except jwt.ExpiredSignatureError:
            return JsonResponse({"message": "user doesn't have valid token"}, status=400)
        except jwt.InvalidTokenError:
            return JsonResponse({"message": "user doesn't have valid token"}, status=400)
            
        return view_func(request, *args, **kwargs)
        
    return wrapped_view
