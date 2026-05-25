from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model

User = get_user_model()

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    # Override default fields to use 'email' instead of 'username'
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)

    # Remove the default 'username' field
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop('username', None)  # Remove default username field

    def validate(self, attrs):
        # Map 'email' to 'username' for authentication
        attrs['username'] = attrs.pop('email')
        return super().validate(attrs)
