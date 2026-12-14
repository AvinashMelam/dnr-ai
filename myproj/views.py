from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from students.models import StudentProfile, Resume
from students.utils import extract_resume_text
from ai_engine.models import AIAnalysis
from ai_engine.parser import parse_analysis
from ai_engine.gemini import generate_resume_analysis
from django.db.models import Avg, Count
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.debug import sensitive_post_parameters
from collections import Counter
from ai_engine.gemini import generate_chat_response
from uuid import uuid4

# -------------------------
# Core
# -------------------------


def home(request):
    return render(request, "core/home.html")


# -------------------------
# Authentication
# -------------------------


@sensitive_post_parameters()
def register(request):
    if request.method == "POST":
        data = request.POST.copy()
        data["password1"] = data.get("password", "")
        data["password2"] = data.get("confirm_password", "")
        form = UserCreationForm(data)
        email = data.get("email", "").strip()
        try:
            validate_email(email)
            if len(email) > 254 or User.objects.filter(email__iexact=email).exists():
                raise ValidationError("Use a different email.")
            if form.is_valid():
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.email = email
                    user.save()
                    StudentProfile.objects.create(user=user)
                messages.success(request, "Account created. Sign in to continue.")
                return redirect("login")
            for error in form.errors.values():
                messages.error(request, error[0])
        except (ValidationError, IntegrityError):
            messages.error(request, "Enter a valid, unused email and username.")
    return render(request, "accounts/register.html")


@sensitive_post_parameters()
def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        User = authenticate(request, username=username, password=password)

        if User is not None:
            login(request, User)
            messages.success(request, "Login Successful.")
            return redirect("dashboard")
        else:
            messages.error(request, "Invalid Credentials.")

    return render(request, "accounts/login.html")


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "Logout Successful")

    return redirect("login")


# -------------------------
# Student
# -------------------------


@login_required(login_url="login")
def dashboard(request):
    profile, _ = StudentProfile.objects.get_or_create(user=request.user)

    latest_resume = (
        Resume.objects.filter(student=profile)
        .select_related("analysis")
        .order_by("-uploaded_at")
        .first()
    )

    analysis = None

    if latest_resume and latest_resume.analysis_status == "Completed":
        analysis = AIAnalysis.objects.filter(resume=latest_resume).first()

    recent_resumes = (
        Resume.objects.filter(student=profile)
        .select_related("analysis")
        .order_by("-uploaded_at")
    )

    context = {
        "profile": profile,
        "resume": latest_resume,
        "analysis": analysis,
        "recent_resumes": recent_resumes,
    }

    return render(request, "students/dashboard.html", context)


@login_required(login_url="login")
@sensitive_post_parameters()
def profile(request):
    # Get profile if exists, otherwise create one
    profile, created = StudentProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        for field in (
            "college_name",
            "branch",
            "career_goal",
            "github",
            "linkedin",
            "portfolio",
            "year",
        ):
            if field in request.POST:
                setattr(profile, field, request.POST[field].strip() or None)
        key = request.POST.get("gemini_api_key", "").strip()
        if request.POST.get("remove_key"):
            profile.gemini_api_key = None
        elif key:
            profile.gemini_api_key = key
        try:
            profile.full_clean(exclude=["gemini_api_key"])
            if (profile.year is not None and not 1 <= profile.year <= 12) or len(
                key
            ) > 255:
                raise ValidationError("Invalid year or key")
            profile.save()
        except ValidationError:
            messages.error(request, "Check your links, year and field lengths.")
            return redirect("profile")
        messages.success(request, "Profile saved.")
        return redirect("dashboard")

    # Latest uploaded resume
    latest_resume = (
        Resume.objects.filter(student=profile)
        .select_related("analysis")
        .order_by("-uploaded_at")
        .first()
    )

    if latest_resume:
        resume_status = "Uploaded"
        analysis_status = latest_resume.analysis_status
    else:
        resume_status = "Not Uploaded"
        analysis_status = "Pending"

    context = {
        "profile": profile,
        "resume_status": resume_status,
        "analysis_status": analysis_status,
    }

    return render(request, "students/profile.html", context)


@login_required(login_url="login")
def resume_upload(request):

    # Get logged-in student's profile
    profile, created = StudentProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        resume_file = request.FILES.get("resume_file")
        job_description = request.POST.get("job_description", "").strip()
        if len(job_description) > 12000:
            messages.error(request, "Use a job description under 12,000 characters.")
            return redirect("resume_upload")
        try:
            text = extract_resume_text(resume_file)
        except Exception:
            messages.error(
                request,
                "Choose a readable text PDF up to 5 MB, 15 pages and 50,000 characters.",
            )
            return redirect("resume_upload")
        resume_file.name = f"{uuid4().hex}.pdf"
        Resume.objects.create(
            student=profile,
            resume_file=resume_file,
            resume_text=text,
            job_description=job_description,
        )

        messages.success(request, "Resume uploaded successfully.")

        return redirect("/resume/history/")

    return render(request, "students/resume_upload.html")


@login_required(login_url="login")
def resume_history(request):

    profile, created = StudentProfile.objects.get_or_create(user=request.user)

    resumes = (
        Resume.objects.filter(student=profile)
        .select_related("analysis")
        .order_by("-uploaded_at")
    )

    context = {
        "resumes": resumes,
        "page_title": "My Resumes",
        "page_description": "Manage your uploaded resumes and analyze them against different job opportunities.",
        "show_upload_button": True,
        "analysis_page": False,
    }

    return render(request, "students/history.html", context)


# The Process of analysis takes place here
@login_required(login_url="login")
@require_POST
def analyze_resume(request, resume_id):
    resume = get_object_or_404(Resume, pk=resume_id, student__user=request.user)
    if hasattr(resume, "analysis"):
        return redirect("analysis", resume.id)
    key = resume.student.gemini_api_key
    if not key:
        messages.error(request, "Add your Gemini API key before analyzing.")
        return redirect("profile")
    try:
        text = resume.resume_text or extract_resume_text(resume.resume_file)
    except Exception:
        messages.error(
            request,
            "The original PDF is unavailable or unreadable. Upload another copy.",
        )
        return redirect("resume_history")
    try:
        data = parse_analysis(
            generate_resume_analysis(text, key, resume.job_description)
        )
    except Exception:
        messages.error(
            request, "No report generated. Check your Gemini key and quota, then retry."
        )
        return redirect("resume_history")
    with transaction.atomic():
        AIAnalysis.objects.get_or_create(resume=resume, defaults=data)
        resume.analysis_status = "Completed"
        resume.resume_text = text
        resume.save(update_fields=["analysis_status", "resume_text"])
    return redirect("analysis", resume.id)


@login_required
def resume_file(request, resume_id):
    resume = get_object_or_404(Resume, pk=resume_id, student__user=request.user)
    try:
        file = resume.resume_file.open("rb")
    except (OSError, ValueError):
        raise Http404
    response = FileResponse(file, as_attachment=True, filename="resume.pdf")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
def analysis(request, resume_id):
    profile, _ = StudentProfile.objects.get_or_create(user=request.user)

    resume = get_object_or_404(Resume, id=resume_id, student=profile)

    analysis = get_object_or_404(AIAnalysis, resume=resume)

    context = {
        "resume": resume,
        "analysis": analysis,
    }

    return render(request, "students/analysis.html", context)


@login_required(login_url="login")
def analysis_history(request):
    profile, _ = StudentProfile.objects.get_or_create(user=request.user)

    resumes = Resume.objects.filter(
        student=profile, analysis_status="Completed"
    ).order_by("-uploaded_at")

    context = {
        "resumes": resumes,
        "page_title": "Analysis History",
        "page_description": "View all AI generated resume analysis reports.",
        "show_upload_button": False,
        "analysis_page": True,
    }

    return render(request, "students/history.html", context)


@login_required(login_url="login")
@user_passes_test(lambda user: user.is_active and user.is_superuser)
def admin_dashboard(request):
    students = StudentProfile.objects.all()
    resumes = Resume.objects.all()
    analyses = AIAnalysis.objects.all()

    total_students = students.count()

    total_resumes = resumes.count()

    total_analysis = analyses.count()

    avg_ats = analyses.aggregate(Avg("ats_score"))["ats_score__avg"] or 0

    avg_technical = (
        analyses.aggregate(Avg("technical_score"))["technical_score__avg"] or 0
    )

    avg_job_match = (
        analyses.aggregate(Avg("job_match_score"))["job_match_score__avg"] or 0
    )

    avg_interview = (
        analyses.aggregate(Avg("interview_readiness_score"))[
            "interview_readiness_score__avg"
        ]
        or 0
    )

    # Resume Quality Analytics

    excellent = analyses.filter(resume_quality="Excellent").count()

    good = analyses.filter(resume_quality="Good").count()

    average = analyses.filter(resume_quality="Average").count()

    poor = analyses.filter(resume_quality="Poor").count()

    total_quality = excellent + good + average + poor

    if total_quality > 0:
        excellent_percent = round((excellent / total_quality) * 100)
        good_percent = round((good / total_quality) * 100)
        average_percent = round((average / total_quality) * 100)
        poor_percent = round((poor / total_quality) * 100)
    else:
        excellent_percent = 0
        good_percent = 0
        average_percent = 0
        poor_percent = 0

    # Branch-wise Students

    branch_stats = (
        StudentProfile.objects.values("branch")
        .annotate(total=Count("id"))
        .order_by("-total")
    )

    # Branch-wise ATS
    branch_ats = (
        analyses.values("resume__student__branch")
        .annotate(avg_ats=Avg("ats_score"))
        .order_by("-avg_ats")
    )

    branch_ats_labels = [i["resume__student__branch"] for i in branch_ats]

    branch_ats_data = [round(i["avg_ats"]) for i in branch_ats]

    # Top Performers

    top_students = analyses.select_related(
        "resume", "resume__student", "resume__student__user"
    ).order_by("-overall_score")[:10]

    # Students Without Resume
    students_without_resume = StudentProfile.objects.filter(
        resumes__isnull=True
    ).count()

    # Interview Readiness
    ready = analyses.filter(interview_readiness_score__gte=80).count()

    almost_ready = analyses.filter(interview_readiness_score__range=(60, 79)).count()

    needs_improvement = analyses.filter(interview_readiness_score__lt=60).count()

    # Branch Performance Leaderboard

    branch_performance = (
        analyses.values("resume__student__branch")
        .annotate(
            avg_ats=Avg("ats_score"),
            avg_technical=Avg("technical_score"),
            avg_job=Avg("job_match_score"),
            avg_interview=Avg("interview_readiness_score"),
        )
        .order_by("-avg_ats")
    )
    branch_labels = []
    branch_ats = []
    branch_technical = []
    branch_job = []
    branch_interview = []

    for branch in branch_performance:
        branch_labels.append(branch["resume__student__branch"] or "Unknown")

        branch_ats.append(round(branch["avg_ats"] or 0))

        branch_technical.append(round(branch["avg_technical"] or 0))

        branch_job.append(round(branch["avg_job"] or 0))

        branch_interview.append(round(branch["avg_interview"] or 0))

    # Interview readyness

    total_interview = ready + almost_ready + needs_improvement

    if total_interview > 0:
        interview_percentage = round(
            (ready * 100 + almost_ready * 70 + needs_improvement * 30) / total_interview
        )
    else:
        interview_percentage = 0

    quality_labels = ["Excellent", "Good", "Average", "Poor"]

    quality_data = [excellent, good, average, poor]

    job_counter = Counter()

    for resume in Resume.objects.all():
        if resume.job_description:
            role = resume.job_description.split("\n")[0].strip()
            job_counter[role] += 1
    top_job_roles = job_counter.most_common(10)

    skill_counter = Counter()

    for analysis in analyses.all():
        if analysis.missing_skills:
            skills = analysis.missing_skills.replace(",", "\n").splitlines()

            for skill in skills:
                skill_counter[skill.strip()] += 1

    top_skills = skill_counter.most_common(10)

    # Pass Context

    context = {
        "total_students": total_students,
        "total_resumes": total_resumes,
        "total_analysis": total_analysis,
        "avg_ats": round(avg_ats),
        "avg_technical": round(avg_technical),
        "avg_job_match": round(avg_job_match),
        "avg_interview": round(avg_interview),
        "branch_stats": branch_stats,
        "branch_ats": branch_ats,
        "excellent": excellent,
        "good": good,
        "average": average,
        "poor": poor,
        "excellent_percent": excellent_percent,
        "good_percent": good_percent,
        "average_percent": average_percent,
        "poor_percent": poor_percent,
        "ready": ready,
        "almost_ready": almost_ready,
        "needs_improvement": needs_improvement,
        "top_students": top_students,
        "students_without_resume": students_without_resume,
    }
    # For Charts
    context["distribution_labels"] = [
        i["branch"] if i["branch"] else "Unknown" for i in branch_stats
    ]

    context["branch_data"] = [i["total"] if i["total"] else 0 for i in branch_stats]

    context["quality_labels"] = quality_labels
    context["quality_data"] = quality_data

    context["branch_ats_labels"] = branch_ats_labels
    context["branch_ats_data"] = branch_ats_data

    context["interview_percentage"] = interview_percentage

    context["branch_performance"] = branch_performance
    context["branch_labels"] = branch_labels
    context["branch_ats"] = branch_ats
    context["branch_technical"] = branch_technical
    context["branch_job"] = branch_job
    context["branch_interview"] = branch_interview
    context["top_job_roles"] = top_job_roles
    context["top_skills"] = top_skills

    return render(request, "management/admin_dashboard.html", context)


def page_not_found(request, exception):
    return render(request, "core/404.html", status=404)


@login_required
@require_POST
@sensitive_post_parameters()
def test_api_key(request):
    key = request.POST.get("api_key", "").strip()
    if not 1 <= len(key) <= 255:
        return JsonResponse({"status": "error", "message": "Enter a key."})
    try:
        generate_chat_response("Reply OK.", key)
    except Exception:
        return JsonResponse({"status": "error", "message": "Check your key or quota."})
    return JsonResponse({"status": "success"})
