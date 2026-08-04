from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from students.models import StudentProfile

import json

from ai_engine.gemini import generate_sql, generate_chat_response
from ai_engine.sql_executor import execute_sql
import time

def chat_page(request):
    return render(request, "ai_chat/chat.html")


@csrf_exempt
def ask_ai(request):

    if request.method != "POST":
        return JsonResponse(
            {"error": "POST request required."},
            status=405
        )

    try:

        data = json.loads(request.body)

        question = data.get("question", "").strip()

        if not question:
            return JsonResponse({
                "answer": "Please enter a question."
            })

        try:
            student_api_key = request.user.student_profile.gemini_api_key

            if not student_api_key:
                    return JsonResponse({
                        "answer": "No Gemini API key is configured for your account."
                    })

        except StudentProfile.DoesNotExist:
            return JsonResponse({
                "answer": "Student profile not found."
            })
    
        # ------------------------------------
        # STEP 1 : Generate SQL
        # ------------------------------------
        t = time.time()
        sql = generate_sql(
            question,
            student_api_key
        )
        print(f"SQL Generation: {time.time() - t:.2f}s")

        if not sql:
            return JsonResponse({
                "answer": "The AI service is temporarily unavailable. Please try again in a few moments."
            })
        print("\nGenerated SQL:\n", sql)

        # ------------------------------------
        # STEP 2 : Execute SQL
        # ------------------------------------
        t = time.time()
        records = execute_sql(sql)
        print(f"Database Query: {time.time() - t:.2f}s")

        print("\nQuery Result:\n", records)

        # ------------------------------------
        # STEP 3 : Ask Gemini to explain
        # ------------------------------------

        prompt = f"""
You are an experienced Placement Officer preparing reports for college management.

Using ONLY the database results:

User Question:
{question}

SQL Executed:
{sql}

Database Result:
{records}

Your audience includes:
- Principal
- Training & Placement Officer
- Department Heads
- College Management
- Students

Your objective is to help management improve student placement outcomes through data-driven insights and recommendations.

Instructions:
• Analyze the database results instead of simply repeating values.
• Provide meaningful insights and observations based on the available data.
• Highlight strengths, weaknesses, risks, and opportunities for improvement.
• Recommend practical actions wherever appropriate.
• Use professional management language suitable for Principals, Placement Officers, and Management.
• Keep the response concise, analytical, and action-oriented.
• Strictly follow the user's requested length (e.g., 2 lines, 3 lines, 5 lines, etc.).
• Do not fabricate or assume information beyond the database results.
• If the data is insufficient, clearly mention that additional information is required.
• Use percentages, averages, and trends only when they help explain the findings.
• Avoid listing raw database values unless the user explicitly requests them.
• Return Bootstrap 5 compatible HTML only.
• Do not use Markdown.
"""
        t = time.time()
        # answer = format_answer(records)
        answer = generate_chat_response(prompt,student_api_key)
        print(f"Friendly Response: {time.time() - t:.2f}s")
        return JsonResponse({

        "answer":answer

        })

    except Exception as e:

        print(e)

        return JsonResponse(
            {
                "error": str(e)
            },
            status=500
        )