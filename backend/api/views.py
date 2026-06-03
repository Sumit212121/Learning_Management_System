import re
import json
import random
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.hashers import make_password, check_password
from django.utils import timezone
from django.db.models import Q

from .models import User, Course, Lecture, Order, Review
from .middleware import is_auth
from .utils import (
    gen_token, 
    send_otp_mail, 
    upload_file_field, 
    get_razorpay_client, 
    get_gemini_keyword
)

# ==========================================
# 0. Request & Serialization Helpers
# ==========================================
def get_request_data(request):
    """
    Parses request body dynamically whether it is JSON or multipart/form-data.
    """
    if request.content_type == 'application/json':
        try:
            return json.loads(request.body.decode('utf-8'))
        except Exception:
            return {}
    else:
        # Multipart form data
        data = {}
        for key in request.POST:
            val = request.POST.get(key)
            if val == 'true':
                data[key] = True
            elif val == 'false':
                data[key] = False
            else:
                data[key] = val
        return data

def serialize_user(user, populate_courses=False):
    if not user:
        return None
    data = {
        "_id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "description": user.description or "",
        "photoUrl": user.photoUrl or "",
        "isOtpVerifed": user.isOtpVerifed,
        "createdAt": user.created_at.isoformat() if user.created_at else "",
        "updatedAt": user.updated_at.isoformat() if user.updated_at else "",
    }
    if populate_courses:
        data["enrolledCourses"] = [serialize_course(c) for c in user.enrolledCourses.all()]
    else:
        data["enrolledCourses"] = [str(c.id) for c in user.enrolledCourses.all()]
    return data

def serialize_lecture(lecture):
    if not lecture:
        return None
    return {
        "_id": str(lecture.id),
        "lectureTitle": lecture.lectureTitle,
        "videoUrl": lecture.videoUrl or "",
        "isPreviewFree": lecture.isPreviewFree,
        "createdAt": lecture.created_at.isoformat() if lecture.created_at else "",
        "updatedAt": lecture.updated_at.isoformat() if lecture.updated_at else "",
    }

def serialize_review(review, populate_user=False):
    if not review:
        return None
    data = {
        "_id": str(review.id),
        "course": str(review.course_id),
        "rating": review.rating,
        "comment": review.comment or "",
        "reviewedAt": review.reviewedAt.isoformat() if review.reviewedAt else "",
        "createdAt": review.created_at.isoformat() if review.created_at else "",
        "updatedAt": review.updated_at.isoformat() if review.updated_at else "",
    }
    if populate_user:
        data["user"] = {
            "_id": str(review.user.id),
            "name": review.user.name,
            "photoUrl": review.user.photoUrl or "",
            "role": review.user.role
        }
    else:
        data["user"] = str(review.user_id)
    return data

def serialize_course(course, populate_lectures=False, populate_reviews=False):
    if not course:
        return None
    data = {
        "_id": str(course.id),
        "title": course.title,
        "subTitle": course.subTitle or "",
        "description": course.description or "",
        "category": course.category,
        "level": course.level or "",
        "price": float(course.price) if course.price is not None else None,
        "thumbnail": course.thumbnail or "",
        "creator": str(course.creator_id),
        "isPublished": course.isPublished,
        "enrolledStudents": [str(s.id) for s in course.enrolledStudents.all()],
        "createdAt": course.created_at.isoformat() if course.created_at else "",
        "updatedAt": course.updated_at.isoformat() if course.updated_at else "",
    }
    if populate_lectures:
        data["lectures"] = [serialize_lecture(l) for l in course.lectures.all()]
    else:
        data["lectures"] = [str(l.id) for l in course.lectures.all()]
        
    if populate_reviews:
        data["reviews"] = [serialize_review(r) for r in course.reviews.all()]
    else:
        data["reviews"] = [str(r.id) for r in course.reviews.all()]
    return data

# ==========================================
# 1. AUTH CONTROLLER VIEWS
# ==========================================
@require_http_methods(["POST"])
def signUp(request):
    try:
        data = get_request_data(request)
        name = data.get("name")
        email = data.get("email")
        password = data.get("password")
        role = data.get("role")
        
        if not name or not email or not password or not role:
            return JsonResponse({"message": "Please enter all fields"}, status=400)
            
        if User.objects.filter(email=email).exists():
            return JsonResponse({"message": "email already exist"}, status=400)
            
        # Email validator pattern
        email_pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
        if not re.match(email_pattern, email):
            return JsonResponse({"message": "Please enter valid Email"}, status=400)
            
        if len(password) < 8:
            return JsonResponse({"message": "Please enter a Strong Password"}, status=400)
            
        hashed_password = make_password(password)
        user = User.objects.create(
            name=name,
            email=email,
            password=hashed_password,
            role=role
        )
        
        token = gen_token(user.id)
        response = JsonResponse(serialize_user(user), status=201)
        response.set_cookie(
            key="token",
            value=token,
            max_age=7 * 24 * 60 * 60,
            httponly=True,
            secure=False,
            samesite="Strict"
        )
        return response
        
    except Exception as e:
        print(f"Signup error: {e}")
        return JsonResponse({"message": f"signUp Error {str(e)}"}, status=500)


@require_http_methods(["POST"])
def login(request):
    try:
        data = get_request_data(request)
        email = data.get("email")
        password = data.get("password")
        
        if not email or not password:
            return JsonResponse({"message": "Please enter all fields"}, status=400)
            
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({"message": "user does not exist"}, status=400)
            
        if not check_password(password, user.password):
            return JsonResponse({"message": "incorrect Password"}, status=400)
            
        token = gen_token(user.id)
        response = JsonResponse(serialize_user(user), status=200)
        response.set_cookie(
            key="token",
            value=token,
            max_age=7 * 24 * 60 * 60,
            httponly=True,
            secure=False,
            samesite="Strict"
        )
        return response
        
    except Exception as e:
        print(f"Login error: {e}")
        return JsonResponse({"message": f"login Error {str(e)}"}, status=500)


@require_http_methods(["GET"])
def logOut(request):
    try:
        response = JsonResponse({"message": "logOut Successfully"}, status=200)
        response.delete_cookie("token")
        return response
    except Exception as e:
        return JsonResponse({"message": f"logout Error {str(e)}"}, status=500)


@require_http_methods(["POST"])
def googleSignup(request):
    try:
        data = get_request_data(request)
        name = data.get("name")
        email = data.get("email")
        role = data.get("role")
        
        if not email:
            return JsonResponse({"message": "Email is required"}, status=400)
            
        user, created = User.objects.get_or_create(
            email=email,
            defaults={"name": name, "role": role}
        )
        
        token = gen_token(user.id)
        response = JsonResponse(serialize_user(user), status=200)
        response.set_cookie(
            key="token",
            value=token,
            max_age=7 * 24 * 60 * 60,
            httponly=True,
            secure=False,
            samesite="Strict"
        )
        return response
        
    except Exception as e:
        print(f"Google Signup error: {e}")
        return JsonResponse({"message": f"googleSignup {str(e)}"}, status=500)


@require_http_methods(["POST"])
def sendOtp(request):
    try:
        data = get_request_data(request)
        email = data.get("email")
        
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({"message": "User not found"}, status=404)
            
        otp = str(random.randint(1000, 9999))
        
        user.resetOtp = otp
        user.otpExpires = timezone.now() + timezone.timedelta(minutes=5)
        user.isOtpVerifed = False
        user.save()
        
        send_otp_mail(email, otp)
        return JsonResponse({"message": "Email Successfully send"}, status=200)
        
    except Exception as e:
        print(f"Send OTP error: {e}")
        return JsonResponse({"message": f"send otp error {str(e)}"}, status=500)


@require_http_methods(["POST"])
def verifyOtp(request):
    try:
        data = get_request_data(request)
        email = data.get("email")
        otp = data.get("otp")
        
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({"message": "Invalid OTP"}, status=400)
            
        if user.resetOtp != otp or not user.otpExpires or user.otpExpires < timezone.now():
            return JsonResponse({"message": "Invalid OTP"}, status=400)
            
        user.isOtpVerifed = True
        user.resetOtp = None
        user.otpExpires = None
        user.save()
        
        return JsonResponse({"message": "OTP varified "}, status=200)
        
    except Exception as e:
        print(f"Verify OTP error: {e}")
        return JsonResponse({"message": f"Varify otp error {str(e)}"}, status=500)


@require_http_methods(["POST"])
def resetPassword(request):
    try:
        data = get_request_data(request)
        email = data.get("email")
        password = data.get("password")
        
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({"message": "OTP verfication required"}, status=404)
            
        if not user.isOtpVerifed:
            return JsonResponse({"message": "OTP verfication required"}, status=404)
            
        hashed_password = make_password(password)
        user.password = hashed_password
        user.isOtpVerifed = False
        user.save()
        
        return JsonResponse({"message": "Password Reset Successfully"}, status=200)
        
    except Exception as e:
        print(f"Reset Password error: {e}")
        return JsonResponse({"message": f"Reset Password error {str(e)}"}, status=500)


# ==========================================
# 2. USER CONTROLLER VIEWS
# ==========================================
@is_auth
@require_http_methods(["GET"])
def getCurrentUser(request):
    try:
        try:
            user = User.objects.prefetch_related('enrolledCourses').get(id=request.user_id)
        except User.DoesNotExist:
            return JsonResponse({"message": "user does not found"}, status=400)
            
        return JsonResponse(serialize_user(user, populate_courses=True), status=200)
    except Exception as e:
        print(f"Get Current User error: {e}")
        return JsonResponse({"message": "get current user error"}, status=400)


@is_auth
@require_http_methods(["POST"])
def UpdateProfile(request):
    try:
        data = get_request_data(request)
        name = data.get("name")
        description = data.get("description")
        
        try:
            user = User.objects.get(id=request.user_id)
        except User.DoesNotExist:
            return JsonResponse({"message": "User not found"}, status=404)
            
        if name:
            user.name = name
        if description:
            user.description = description
            
        # Handle file upload if present
        if request.FILES and 'photoUrl' in request.FILES:
            photo_file = request.FILES['photoUrl']
            secure_url = upload_file_field(photo_file)
            if secure_url:
                user.photoUrl = secure_url
                
        user.save()
        return JsonResponse(serialize_user(user), status=200)
        
    except Exception as e:
        print(f"Update Profile error: {e}")
        return JsonResponse({"message": f"Update Profile Error {str(e)}"}, status=500)


# ==========================================
# 3. COURSE CONTROLLER VIEWS
# ==========================================
@is_auth
@require_http_methods(["POST"])
def createCourse(request):
    try:
        data = get_request_data(request)
        title = data.get("title")
        category = data.get("category")
        
        if not title or not category:
            return JsonResponse({"message": "title and category is required"}, status=400)
            
        try:
            creator_user = User.objects.get(id=request.user_id)
        except User.DoesNotExist:
            return JsonResponse({"message": "Creator user not found"}, status=400)
            
        course = Course.objects.create(
            title=title,
            category=category,
            creator=creator_user
        )
        return JsonResponse(serialize_course(course), status=201)
        
    except Exception as e:
        return JsonResponse({"message": f"Failed to create course {str(e)}"}, status=500)


@require_http_methods(["GET"])
def getPublishedCourses(request):
    try:
        # Pre-populate lectures and reviews to match Node Mongoose pre-populate logic
        courses = Course.objects.filter(isPublished=True).prefetch_related('lectures', 'reviews')
        courses_data = [serialize_course(c, populate_lectures=True, populate_reviews=True) for c in courses]
        return JsonResponse(courses_data, safe=False, status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to get All courses {str(e)}"}, status=500)


@is_auth
@require_http_methods(["GET"])
def getCreatorCourses(request):
    try:
        courses = Course.objects.filter(creator_id=request.user_id)
        courses_data = [serialize_course(c) for c in courses]
        return JsonResponse(courses_data, safe=False, status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to get creator courses {str(e)}"}, status=500)


@is_auth
@require_http_methods(["POST"])
def editCourse(request, courseId):
    try:
        data = get_request_data(request)
        title = data.get("title")
        subTitle = data.get("subTitle")
        description = data.get("description")
        category = data.get("category")
        level = data.get("level")
        price = data.get("price")
        is_published = data.get("isPublished")
        
        try:
            course = Course.objects.get(id=courseId)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        if title is not None:
            course.title = title
        if subTitle is not None:
            course.subTitle = subTitle
        if description is not None:
            course.description = description
        if category is not None:
            course.category = category
        if level is not None:
            course.level = level
        if price is not None:
            try:
                course.price = float(price)
            except ValueError:
                pass
        if is_published is not None:
            # Handle forms sending strings
            if isinstance(is_published, str):
                course.isPublished = is_published.lower() == 'true'
            else:
                course.isPublished = bool(is_published)
                
        # Handle thumbnail file upload
        if request.FILES and 'thumbnail' in request.FILES:
            thumbnail_file = request.FILES['thumbnail']
            secure_url = upload_file_field(thumbnail_file)
            if secure_url:
                course.thumbnail = secure_url
                
        course.save()
        return JsonResponse(serialize_course(course), status=201)
        
    except Exception as e:
        print(f"Edit Course Error: {e}")
        return JsonResponse({"message": f"Failed to update course {str(e)}"}, status=500)


@is_auth
@require_http_methods(["GET"])
def getCourseById(request, courseId):
    try:
        try:
            course = Course.objects.get(id=courseId)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        return JsonResponse(serialize_course(course), status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to get course {str(e)}"}, status=500)


@is_auth
@require_http_methods(["DELETE"])
def removeCourse(request, courseId):
    try:
        try:
            course = Course.objects.get(id=courseId)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        course.delete()
        return JsonResponse({"message": "Course Removed Successfully"}, status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to remove course {str(e)}"}, status=500)


@is_auth
@require_http_methods(["POST"])
def createLecture(request, courseId):
    try:
        data = get_request_data(request)
        lecture_title = data.get("lectureTitle")
        
        if not lecture_title:
            return JsonResponse({"message": "Lecture Title required"}, status=400)
            
        try:
            course = Course.objects.get(id=courseId)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        lecture = Lecture.objects.create(
            lectureTitle=lecture_title,
            course=course
        )
        
        return JsonResponse({
            "lecture": serialize_lecture(lecture),
            "course": serialize_course(course)
        }, status=201)
        
    except Exception as e:
        print(f"Create Lecture error: {e}")
        return JsonResponse({"message": f"Failed to Create Lecture {str(e)}"}, status=500)


@is_auth
@require_http_methods(["GET"])
def getCourseLecture(request, courseId):
    try:
        try:
            course = Course.objects.prefetch_related('lectures').get(id=courseId)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        return JsonResponse(serialize_course(course, populate_lectures=True), status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to get Lectures {str(e)}"}, status=500)


@is_auth
@require_http_methods(["POST"])
def editLecture(request, lectureId):
    try:
        data = get_request_data(request)
        is_preview_free = data.get("isPreviewFree")
        lecture_title = data.get("lectureTitle")
        
        try:
            lecture = Lecture.objects.get(id=lectureId)
        except Lecture.DoesNotExist:
            return JsonResponse({"message": "Lecture not found"}, status=404)
            
        if lecture_title:
            lecture.lectureTitle = lecture_title
            
        if is_preview_free is not None:
            if isinstance(is_preview_free, str):
                lecture.isPreviewFree = is_preview_free.lower() == 'true'
            else:
                lecture.isPreviewFree = bool(is_preview_free)
                
        # Handle videoUrl file upload
        if request.FILES and 'videoUrl' in request.FILES:
            video_file = request.FILES['videoUrl']
            secure_url = upload_file_field(video_file)
            if secure_url:
                lecture.videoUrl = secure_url
                
        lecture.save()
        return JsonResponse(serialize_lecture(lecture), status=200)
        
    except Exception as e:
        print(f"Edit Lecture error: {e}")
        return JsonResponse({"message": f"Failed to edit Lectures {str(e)}"}, status=500)


@is_auth
@require_http_methods(["DELETE"])
def removeLecture(request, lectureId):
    try:
        try:
            lecture = Lecture.objects.get(id=lectureId)
        except Lecture.DoesNotExist:
            return JsonResponse({"message": "Lecture not found"}, status=404)
            
        lecture.delete()
        return JsonResponse({"message": "Lecture Remove Successfully"}, status=200)
    except Exception as e:
        return JsonResponse({"message": f"Failed to remove Lectures {str(e)}"}, status=500)


@is_auth
@require_http_methods(["POST"])
def getCreatorById(request):
    try:
        data = get_request_data(request)
        user_id = data.get("userId")
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return JsonResponse({"message": "User not found"}, status=404)
            
        return JsonResponse(serialize_user(user), status=200)
    except Exception as e:
        print(f"Get Creator Error: {e}")
        return JsonResponse({"message": "get Creator error"}, status=500)


# ==========================================
# 4. REVIEW CONTROLLER VIEWS
# ==========================================
@is_auth
@require_http_methods(["POST"])
def addReview(request):
    try:
        data = get_request_data(request)
        rating = data.get("rating")
        comment = data.get("comment")
        course_id = data.get("courseId")
        
        if not rating or not course_id:
            return JsonResponse({"message": "rating and courseId are required"}, status=400)
            
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        # Prevent duplicates
        if Review.objects.filter(course_id=course_id, user_id=request.user_id).exists():
            return JsonResponse({"message": "You have already reviewed this course"}, status=400)
            
        try:
            user = User.objects.get(id=request.user_id)
        except User.DoesNotExist:
            return JsonResponse({"message": "User not found"}, status=400)
            
        review = Review.objects.create(
            course=course,
            user=user,
            rating=int(rating),
            comment=comment or ""
        )
        
        return JsonResponse(serialize_review(review), status=201)
        
    except Exception as e:
        print(f"Add Review error: {e}")
        return JsonResponse({"message": "Server error"}, status=500)


@require_http_methods(["GET"])
def getAllReviews(request):
    try:
        # Populate user, sorted latest first
        reviews = Review.objects.select_related('user').order_by('-reviewedAt')
        reviews_data = [serialize_review(r, populate_user=True) for r in reviews]
        return JsonResponse(reviews_data, safe=False, status=200)
    except Exception as e:
        print(f"Get All Reviews error: {e}")
        return JsonResponse({"message": "Failed to fetch reviews"}, status=500)


# ==========================================
# 5. PAYMENT CONTROLLER VIEWS
# ==========================================
@require_http_methods(["POST"])
def createOrder(request):
    try:
        data = get_request_data(request)
        course_id = data.get("courseId")
        
        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return JsonResponse({"message": "Course not found"}, status=404)
            
        client = get_razorpay_client()
        options = {
            "amount": int(course.price * 100),  # In paisa
            "currency": "INR",
            "receipt": str(course_id)
        }
        
        order = client.order.create(data=options)
        return JsonResponse(order, status=200)
        
    except Exception as e:
        print(f"Create Order error: {e}")
        return JsonResponse({"message": f"Order creation failed {str(e)}"}, status=500)


@require_http_methods(["POST"])
def verifyPayment(request):
    try:
        data = get_request_data(request)
        razorpay_order_id = data.get("razorpay_order_id")
        course_id = data.get("courseId")
        user_id = data.get("userId")
        
        client = get_razorpay_client()
        order_info = client.order.fetch(razorpay_order_id)
        
        if order_info.get("status") == "paid":
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return JsonResponse({"message": "User not found"}, status=400)
                
            try:
                course = Course.objects.get(id=course_id)
            except Course.DoesNotExist:
                return JsonResponse({"message": "Course not found"}, status=400)
                
            # Update user and course enrollment
            if not user.enrolledCourses.filter(id=course_id).exists():
                user.enrolledCourses.add(course)
                user.save()
                
            if not course.enrolledStudents.filter(id=user_id).exists():
                course.enrolledStudents.add(user)
                course.save()
                
            return JsonResponse({"message": "Payment verified and enrollment successful"}, status=200)
        else:
            return JsonResponse({"message": "Payment verification failed (invalid signature)"}, status=400)
            
    except Exception as e:
        print(f"Verify Payment error: {e}")
        return JsonResponse({"message": "Internal server error during payment verification"}, status=500)


# ==========================================
# 6. AI CONTROLLER VIEWS
# ==========================================
@require_http_methods(["POST"])
def searchWithAi(request):
    try:
        data = get_request_data(request)
        input_query = data.get("input")
        
        if not input_query:
            return JsonResponse({"message": "Search query is required"}, status=400)
            
        # Get resolved keyword using Gemini AI
        keyword = get_gemini_keyword(input_query)
        
        # Case-insensitive Q filters
        q_filter_input = (
            Q(title__icontains=input_query) |
            Q(subTitle__icontains=input_query) |
            Q(description__icontains=input_query) |
            Q(category__icontains=input_query) |
            Q(level__icontains=input_query)
        )
        
        courses = Course.objects.filter(Q(isPublished=True) & q_filter_input)
        
        if courses.exists():
            courses_data = [serialize_course(c) for c in courses]
            return JsonResponse(courses_data, safe=False, status=200)
        else:
            # Fallback to resolved keyword
            q_filter_keyword = (
                Q(title__icontains=keyword) |
                Q(subTitle__icontains=keyword) |
                Q(description__icontains=keyword) |
                Q(category__icontains=keyword) |
                Q(level__icontains=keyword)
            )
            courses = Course.objects.filter(Q(isPublished=True) & q_filter_keyword)
            courses_data = [serialize_course(c) for c in courses]
            return JsonResponse(courses_data, safe=False, status=200)
            
    except Exception as e:
        print(f"Search With AI error: {e}")
        return JsonResponse({"message": f"AI search failed {str(e)}"}, status=500)
