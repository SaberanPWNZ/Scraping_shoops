from django.contrib.auth.views import LogoutView, LoginView
from django.urls import path

from .views import login_view, profile_view, profile_edit_view, user_register


urlpatterns = [
    path("register/", user_register, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("profile/", profile_view, name="profile"),
    path("profile-edit/", profile_edit_view, name="profile_edit"),
]
