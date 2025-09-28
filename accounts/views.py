from django.shortcuts import render

# Create your views here.

from django.contrib.auth.models import User
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import smart_bytes, smart_str
from django.core.mail import EmailMessage

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.generics import RetrieveUpdateDestroyAPIView

from .serializers import RegisterSerializer, UserSerializer

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

# 1) Register
class RegisterView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response({"detail": "User registered."}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# 2) Login -> we will use SimpleJWT's TokenObtainPairView in urls (no custom code needed)

# 3) Logout (blacklist refresh token)
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response({"detail": "Refresh token required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({"detail": "Logged out."}, status=status.HTTP_205_RESET_CONTENT)
        except Exception as e:
            return Response({"detail": "Invalid token."}, status=status.HTTP_400_BAD_REQUEST)

# 4) Password reset (send email with uid + token)
class PasswordResetView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        email = request.data.get("email")
        if not email:
            return Response({"detail": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # For security, don't reveal whether the email exists. You can return success anyway.
            return Response({"detail": "If an account with that email exists, a reset link has been sent."})
        token_generator = PasswordResetTokenGenerator()
        uidb64 = urlsafe_base64_encode(smart_bytes(user.id))
        token = token_generator.make_token(user)
        # Example reset link - in real app, FRONTEND_URL should be the actual front-end page to accept new password
        reset_link = f"http://frontend.example.com/password-reset-confirm/{uidb64}/{token}/"
        # build email
        email_body = f"Hello {user.username},\nUse the link below to reset your password:\n{reset_link}"
        email_message = EmailMessage(subject="Password Reset", body=email_body, to=[user.email])
        email_message.send()
        return Response({"detail": "If an account with that email exists, a reset link has been sent."})

# 5) Password reset confirm (the front-end collects new password and sends to API)
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        uidb64 = request.data.get("uidb64")
        token = request.data.get("token")
        new_password = request.data.get("new_password")
        if not uidb64 or not token or not new_password:
            return Response({"detail": "uidb64, token and new_password are required."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            uid = smart_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except Exception as e:
            return Response({"detail": "Invalid uid."}, status=status.HTTP_400_BAD_REQUEST)
        token_generator = PasswordResetTokenGenerator()
        if not token_generator.check_token(user, token):
            return Response({"detail": "Invalid or expired token."}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(new_password)
        user.save()
        return Response({"detail": "Password has been reset."})

# 6) Profile view: allow logged-in user to view/update/delete their own profile
class ProfileView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
