from django.urls import path
from . import views

urlpatterns = [
    # Auth Router
    path('auth/signup', views.signUp),
    path('auth/login', views.login),
    path('auth/logout', views.logOut),
    path('auth/googlesignup', views.googleSignup),
    path('auth/sendotp', views.sendOtp),
    path('auth/verifyotp', views.verifyOtp),
    path('auth/resetpassword', views.resetPassword),
    
    # User Router
    path('user/currentuser', views.getCurrentUser),
    path('user/updateprofile', views.UpdateProfile),
    
    # Course Router
    path('course/create', views.createCourse),
    path('course/getpublishedcoures', views.getPublishedCourses),
    path('course/getcreatorcourses', views.getCreatorCourses),
    path('course/editcourse/<int:courseId>', views.editCourse),
    path('course/getcourse/<int:courseId>', views.getCourseById),
    path('course/removecourse/<int:courseId>', views.removeCourse),
    path('course/createlecture/<int:courseId>', views.createLecture),
    path('course/getcourselecture/<int:courseId>', views.getCourseLecture),
    path('course/editlecture/<int:lectureId>', views.editLecture),
    path('course/removelecture/<int:lectureId>', views.removeLecture),
    path('course/getcreator', views.getCreatorById),
    
    # Payment Router
    path('payment/create-order', views.createOrder),
    path('payment/verify-payment', views.verifyPayment),
    
    # Review Router
    path('review/givereview', views.addReview),
    path('review/allReview', views.getAllReviews),
    
    # AI Router
    path('ai/search', views.searchWithAi),
]
