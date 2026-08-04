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

Instructions:
- Do not simply repeat the values.
- Analyze the data.
- Highlight trends and observations.
- Mention strengths and weaknesses.
- Keep the response concise.
- If the user asks for 2 lines, answer in exactly 2 meaningful sentences.
- If the user asks for 5 lines, answer in exactly 5 meaningful sentences.
- Use professional management language instead of listing raw numbers.
- Return Bootstrap 5 compatible HTML only.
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