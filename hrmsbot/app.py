from flask import Flask, render_template_string, request, jsonify
from flask_cors import CORS
import json
from datetime import datetime
import re
import PyPDF2
import io
import base64

app = Flask(__name__)
CORS(app)

# In-memory storage (replace with database in production)
employees = []
leave_requests = []
attendance = []

# Enhanced AI-based resume parsing and screening
def extract_text_from_pdf(file_data):
    """Extract text from PDF file"""
    try:
        pdf_file = io.BytesIO(base64.b64decode(file_data.split(',')[1]))
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        return text
    except Exception as e:
        return ""

def extract_email(text):
    """Extract email from resume text"""
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, text)
    return emails[0] if emails else ""

def extract_phone(text):
    """Extract phone number from resume text"""
    phone_patterns = [
        r'\+?\d{1,3}[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
        r'\d{10}',
        r'\(\d{3}\)\s*\d{3}[-.\s]?\d{4}'
    ]
    for pattern in phone_patterns:
        phones = re.findall(pattern, text)
        if phones:
            return phones[0]
    return ""

def extract_name(text):
    """Extract candidate name (usually first line or near top)"""
    lines = text.strip().split('\n')
    for line in lines[:5]:
        line = line.strip()
        if len(line) > 3 and len(line) < 50 and not '@' in line and not any(char.isdigit() for char in line):
            if not any(keyword in line.lower() for keyword in ['resume', 'cv', 'curriculum', 'profile', 'summary']):
                return line
    return ""

def extract_education(text):
    """Extract education information"""
    education_keywords = ['bachelor', 'master', 'phd', 'btech', 'mtech', 'bsc', 'msc', 'mba', 
                         'degree', 'university', 'college', 'engineering', 'computer science']
    education = []
    lines = text.lower().split('\n')
    
    for i, line in enumerate(lines):
        if any(keyword in line for keyword in education_keywords):
            education.append(lines[i] if i < len(lines) else line)
    
    return ', '.join(education[:3]) if education else "Not found"

def extract_experience(text):
    """Extract years of experience"""
    experience_patterns = [
        r'(\d+)\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:experience|exp)',
        r'experience[:\s]+(\d+)\+?\s*(?:years?|yrs?)',
    ]
    
    for pattern in experience_patterns:
        matches = re.findall(pattern, text.lower())
        if matches:
            return f"{matches[0]} years"
    
    # Count job positions as rough estimate
    job_count = len(re.findall(r'(?:software|developer|engineer|analyst|manager|specialist)', text.lower()))
    if job_count > 0:
        return f"~{min(job_count * 2, 10)} years (estimated)"
    
    return "Not specified"

def extract_skills(text):
    """Extract technical skills"""
    all_skills = {
        'programming': ['python', 'java', 'javascript', 'c++', 'c#', 'ruby', 'go', 'rust', 
                       'php', 'swift', 'kotlin', 'typescript', 'scala', 'r'],
        'web': ['html', 'css', 'react', 'angular', 'vue', 'node.js', 'express', 'django', 
               'flask', 'spring', 'asp.net', 'jquery', 'bootstrap', 'tailwind'],
        'database': ['sql', 'mysql', 'postgresql', 'mongodb', 'oracle', 'redis', 'cassandra', 
                    'dynamodb', 'sqlite', 'mariadb'],
        'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes', 'jenkins', 'terraform', 
                 'ansible', 'cloud computing'],
        'data_science': ['machine learning', 'deep learning', 'ai', 'data science', 'tensorflow', 
                        'pytorch', 'pandas', 'numpy', 'scikit-learn', 'nlp', 'computer vision'],
        'tools': ['git', 'github', 'gitlab', 'jira', 'agile', 'scrum', 'ci/cd', 'linux', 
                 'unix', 'rest api', 'graphql', 'microservices']
    }
    
    text_lower = text.lower()
    found_skills = {}
    
    for category, skills in all_skills.items():
        matched = [skill for skill in skills if skill in text_lower]
        if matched:
            found_skills[category] = matched
    
    return found_skills

def calculate_ai_score(skills_dict, experience, education):
    """Calculate comprehensive AI score"""
    score = 0
    
    # Skills scoring (60 points max)
    total_skills = sum(len(skills) for skills in skills_dict.values())
    score += min(total_skills * 3, 60)
    
    # Experience scoring (25 points max)
    if 'years' in experience.lower():
        try:
            years = int(re.findall(r'\d+', experience)[0])
            score += min(years * 5, 25)
        except:
            score += 10
    
    # Education scoring (15 points max)
    edu_lower = education.lower()
    if any(deg in edu_lower for deg in ['phd', 'doctorate']):
        score += 15
    elif any(deg in edu_lower for deg in ['master', 'mtech', 'msc', 'mba']):
        score += 12
    elif any(deg in edu_lower for deg in ['bachelor', 'btech', 'bsc', 'degree']):
        score += 10
    
    return min(score, 100)

def ai_resume_screen(resume_text, auto_parsed_data=None):
    """Enhanced AI-based resume screening with detailed analysis"""
    
    if auto_parsed_data:
        skills_dict = auto_parsed_data['skills']
        experience = auto_parsed_data['experience']
        education = auto_parsed_data['education']
    else:
        skills_dict = extract_skills(resume_text)
        experience = extract_experience(resume_text)
        education = extract_education(resume_text)
    
    score = calculate_ai_score(skills_dict, experience, education)
    
    # Flatten skills for display
    all_matched_skills = []
    for category, skills in skills_dict.items():
        all_matched_skills.extend(skills)
    
    if score >= 70:
        status = "Highly Recommended"
        feedback = "Excellent candidate with strong technical background"
    elif score >= 50:
        status = "Recommended"
        feedback = "Good candidate, worth interviewing"
    elif score >= 30:
        status = "Maybe"
        feedback = "Meets some requirements, needs further evaluation"
    else:
        status = "Not Recommended"
        feedback = "Limited match with job requirements"
    
    return {
        "score": score,
        "matched_skills": all_matched_skills,
        "skills_by_category": skills_dict,
        "status": status,
        "feedback": feedback,
        "experience": experience,
        "education": education
    }

# AI-based leave approval prediction
def ai_leave_prediction(leave_data):
    """Simple rule-based leave approval prediction"""
    days = leave_data.get('days', 0)
    reason = leave_data.get('reason', '').lower()
    
    # Simple logic
    if 'emergency' in reason or 'medical' in reason:
        return {"prediction": "Approved", "confidence": 95}
    elif days <= 3:
        return {"prediction": "Approved", "confidence": 85}
    elif days <= 7:
        return {"prediction": "Approved", "confidence": 70}
    else:
        return {"prediction": "Needs Review", "confidence": 50}

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/parse-resume', methods=['POST'])
def parse_resume():
    """Parse resume and auto-fill candidate information"""
    data = request.json
    file_data = data.get('file', '')
    
    # Extract text from PDF
    if file_data and 'pdf' in file_data:
        resume_text = extract_text_from_pdf(file_data)
    else:
        resume_text = data.get('text', '')
    
    if not resume_text:
        return jsonify({"success": False, "error": "Could not extract text from resume"})
    
    # Parse resume
    parsed_data = {
        "name": extract_name(resume_text),
        "email": extract_email(resume_text),
        "phone": extract_phone(resume_text),
        "education": extract_education(resume_text),
        "experience": extract_experience(resume_text),
        "skills": extract_skills(resume_text),
        "resume_text": resume_text
    }
    
    return jsonify({"success": True, "parsed_data": parsed_data})

@app.route('/api/screen-resume', methods=['POST'])
def screen_resume():
    data = request.json
    resume_text = data.get('resume_text', data.get('resume', ''))
    name = data.get('name', '')
    email = data.get('email', '')
    phone = data.get('phone', '')
    education = data.get('education', '')
    experience = data.get('experience', '')
    
    # Prepare parsed data if available
    auto_parsed_data = None
    if education or experience:
        auto_parsed_data = {
            'skills': extract_skills(resume_text),
            'experience': experience,
            'education': education
        }
    
    result = ai_resume_screen(resume_text, auto_parsed_data)
    
    candidate = {
        "id": len(employees) + 1,
        "name": name,
        "email": email,
        "phone": phone,
        "education": education,
        "experience": experience,
        "resume": resume_text,
        "screening_result": result,
        "date": datetime.now().strftime("%Y-%m-%d")
    }
    
    employees.append(candidate)
    
    return jsonify({"success": True, "result": result, "candidate": candidate})

@app.route('/api/add-employee', methods=['POST'])
def add_employee():
    data = request.json
    employee = {
        "id": len(employees) + 1,
        "name": data.get('name'),
        "email": data.get('email'),
        "position": data.get('position'),
        "department": data.get('department'),
        "joining_date": datetime.now().strftime("%Y-%m-%d")
    }
    employees.append(employee)
    return jsonify({"success": True, "employee": employee})

@app.route('/api/employees', methods=['GET'])
def get_employees():
    return jsonify({"employees": employees})

@app.route('/api/leave-request', methods=['POST'])
def leave_request_submit():
    data = request.json
    prediction = ai_leave_prediction(data)
    
    leave = {
        "id": len(leave_requests) + 1,
        "employee_name": data.get('employee_name'),
        "reason": data.get('reason'),
        "days": data.get('days'),
        "from_date": data.get('from_date'),
        "to_date": data.get('to_date'),
        "prediction": prediction,
        "date": datetime.now().strftime("%Y-%m-%d")
    }
    
    leave_requests.append(leave)
    return jsonify({"success": True, "leave": leave, "prediction": prediction})

@app.route('/api/leave-requests', methods=['GET'])
def get_leave_requests():
    return jsonify({"leave_requests": leave_requests})

@app.route('/api/mark-attendance', methods=['POST'])
def mark_attendance():
    data = request.json
    att = {
        "id": len(attendance) + 1,
        "employee_name": data.get('employee_name'),
        "status": data.get('status'),
        "date": datetime.now().strftime("%Y-%m-%d"),
        "time": datetime.now().strftime("%H:%M:%S")
    }
    attendance.append(att)
    return jsonify({"success": True, "attendance": att})

@app.route('/api/attendance', methods=['GET'])
def get_attendance():
    return jsonify({"attendance": attendance})

# HTML Template
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI-Powered HRMS</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
        }

        header {
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            margin-bottom: 30px;
            text-align: center;
        }

        h1 {
            color: #667eea;
            font-size: 2.5em;
        }

        .subtitle {
            color: #666;
            margin-top: 10px;
        }

        .tabs {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }

        .tab {
            padding: 12px 25px;
            background: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            transition: all 0.3s;
            box-shadow: 0 3px 10px rgba(0,0,0,0.1);
        }

        .tab:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
        }

        .tab.active {
            background: #667eea;
            color: white;
        }

        .content {
            display: none;
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }

        .content.active {
            display: block;
        }

        .form-group {
            margin-bottom: 20px;
        }

        label {
            display: block;
            margin-bottom: 8px;
            color: #333;
            font-weight: 600;
        }

        input, textarea, select {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e0e0;
            border-radius: 5px;
            font-size: 14px;
            transition: border-color 0.3s;
        }

        input:focus, textarea:focus, select:focus {
            outline: none;
            border-color: #667eea;
        }

        textarea {
            min-height: 150px;
            resize: vertical;
        }

        button {
            background: #667eea;
            color: white;
            padding: 12px 30px;
            border: none;
            border-radius: 5px;
            font-size: 16px;
            cursor: pointer;
            transition: all 0.3s;
        }

        button:hover {
            background: #5568d3;
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }

        .result {
            margin-top: 20px;
            padding: 20px;
            background: #f5f5f5;
            border-radius: 5px;
            display: none;
        }

        .result.show {
            display: block;
        }

        .score-badge {
            display: inline-block;
            padding: 10px 20px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 18px;
        }

        .score-high {
            background: #4caf50;
            color: white;
        }

        .score-medium {
            background: #ff9800;
            color: white;
        }

        .score-low {
            background: #f44336;
            color: white;
        }

        .skills-list {
            margin-top: 15px;
        }

        .skill-tag {
            display: inline-block;
            background: #667eea;
            color: white;
            padding: 5px 15px;
            border-radius: 15px;
            margin: 5px;
            font-size: 14px;
        }

        .list-container {
            margin-top: 20px;
        }

        .list-item {
            background: #f9f9f9;
            padding: 15px;
            margin-bottom: 10px;
            border-radius: 5px;
            border-left: 4px solid #667eea;
        }

        .prediction {
            margin-top: 15px;
            padding: 15px;
            border-radius: 5px;
            font-weight: bold;
        }

        .prediction.approved {
            background: #e8f5e9;
            color: #2e7d32;
        }

        .category-section {
            margin: 15px 0;
            padding: 15px;
            background: white;
            border-radius: 5px;
            border-left: 3px solid #667eea;
        }

        .category-title {
            font-weight: bold;
            color: #667eea;
            margin-bottom: 10px;
            text-transform: capitalize;
        }

        .info-box {
            background: #f0f4ff;
            padding: 10px;
            border-radius: 5px;
            margin: 10px 0;
        }

        .info-label {
            font-weight: bold;
            color: #333;
        }

        .loading {
            text-align: center;
            padding: 20px;
            color: #667eea;
        }

        input[type="file"] {
            padding: 10px;
            border: 2px dashed #667eea;
            background: #f9f9ff;
        }

        input[type="file"]:hover {
            background: #f0f4ff;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🤖 AI-Powered HRMS</h1>
            <p class="subtitle">Smart Human Resource Management System</p>
        </header>

        <div class="tabs">
            <button class="tab active" onclick="showTab('resume')">AI Resume Screening</button>
            <button class="tab" onclick="showTab('employee')">Add Employee</button>
            <button class="tab" onclick="showTab('leave')">Leave Request</button>
            <button class="tab" onclick="showTab('attendance')">Attendance</button>
            <button class="tab" onclick="showTab('view')">View Records</button>
        </div>

        <div id="resume" class="content active">
            <h2>🤖 AI Resume Screening with Auto-Fill</h2>
            <p style="color: #666; margin-bottom: 20px;">Upload a PDF resume or paste text - AI will automatically extract and fill all details!</p>
            
            <form onsubmit="screenResume(event)">
                <div class="form-group">
                    <label>📄 Upload Resume (PDF)</label>
                    <input type="file" id="resume_file" accept=".pdf" onchange="handleFileUpload(event)">
                    <small style="color: #666;">Or paste resume text below</small>
                </div>

                <div class="form-group">
                    <label>Candidate Name <span style="color: #667eea;">(Auto-filled)</span></label>
                    <input type="text" id="candidate_name" required>
                </div>
                <div class="form-group">
                    <label>Email <span style="color: #667eea;">(Auto-filled)</span></label>
                    <input type="email" id="candidate_email" required>
                </div>
                <div class="form-group">
                    <label>Phone <span style="color: #667eea;">(Auto-filled)</span></label>
                    <input type="text" id="candidate_phone">
                </div>
                <div class="form-group">
                    <label>Education <span style="color: #667eea;">(Auto-filled)</span></label>
                    <input type="text" id="candidate_education">
                </div>
                <div class="form-group">
                    <label>Experience <span style="color: #667eea;">(Auto-filled)</span></label>
                    <input type="text" id="candidate_experience">
                </div>
                <div class="form-group">
                    <label>Resume Text <span style="color: #667eea;">(Auto-filled from PDF or paste here)</span></label>
                    <textarea id="resume_text" required placeholder="Upload PDF or paste resume text here..."></textarea>
                </div>
                <button type="submit">🔍 AI Screen & Analyze Resume</button>
            </form>
            <div id="resume_result" class="result"></div>
        </div>

        <div id="employee" class="content">
            <h2>Add New Employee</h2>
            <form onsubmit="addEmployee(event)">
                <div class="form-group">
                    <label>Name</label>
                    <input type="text" id="emp_name" required>
                </div>
                <div class="form-group">
                    <label>Email</label>
                    <input type="email" id="emp_email" required>
                </div>
                <div class="form-group">
                    <label>Position</label>
                    <input type="text" id="emp_position" required>
                </div>
                <div class="form-group">
                    <label>Department</label>
                    <select id="emp_department" required>
                        <option value="">Select Department</option>
                        <option value="IT">IT</option>
                        <option value="HR">HR</option>
                        <option value="Finance">Finance</option>
                        <option value="Marketing">Marketing</option>
                        <option value="Sales">Sales</option>
                    </select>
                </div>
                <button type="submit">➕ Add Employee</button>
            </form>
            <div id="employee_result" class="result"></div>
        </div>

        <div id="leave" class="content">
            <h2>AI Leave Request Prediction</h2>
            <form onsubmit="submitLeave(event)">
                <div class="form-group">
                    <label>Employee Name</label>
                    <input type="text" id="leave_emp_name" required>
                </div>
                <div class="form-group">
                    <label>Reason</label>
                    <input type="text" id="leave_reason" required placeholder="e.g., Medical emergency, Vacation, Personal work">
                </div>
                <div class="form-group">
                    <label>Number of Days</label>
                    <input type="number" id="leave_days" required min="1">
                </div>
                <div class="form-group">
                    <label>From Date</label>
                    <input type="date" id="leave_from" required>
                </div>
                <div class="form-group">
                    <label>To Date</label>
                    <input type="date" id="leave_to" required>
                </div>
                <button type="submit">🤖 Get AI Prediction</button>
            </form>
            <div id="leave_result" class="result"></div>
        </div>

        <div id="attendance" class="content">
            <h2>Mark Attendance</h2>
            <form onsubmit="markAttendance(event)">
                <div class="form-group">
                    <label>Employee Name</label>
                    <input type="text" id="att_emp_name" required>
                </div>
                <div class="form-group">
                    <label>Status</label>
                    <select id="att_status" required>
                        <option value="">Select Status</option>
                        <option value="Present">Present</option>
                        <option value="Absent">Absent</option>
                        <option value="Half Day">Half Day</option>
                        <option value="Work From Home">Work From Home</option>
                    </select>
                </div>
                <button type="submit">✅ Mark Attendance</button>
            </form>
            <div id="attendance_result" class="result"></div>
        </div>

        <div id="view" class="content">
            <h2>View All Records</h2>
            <button onclick="loadRecords()">🔄 Refresh Records</button>
            <div class="list-container">
                <h3>Employees</h3>
                <div id="employees_list"></div>
                <h3 style="margin-top: 30px;">Leave Requests</h3>
                <div id="leaves_list"></div>
                <h3 style="margin-top: 30px;">Attendance</h3>
                <div id="attendance_list"></div>
            </div>
        </div>
    </div>

    <script>
        let parsedResumeText = '';

        function showTab(tabName) {
            const tabs = document.querySelectorAll('.tab');
            const contents = document.querySelectorAll('.content');
            
            tabs.forEach(tab => tab.classList.remove('active'));
            contents.forEach(content => content.classList.remove('active'));
            
            event.target.classList.add('active');
            document.getElementById(tabName).classList.add('active');
        }

        async function handleFileUpload(event) {
            const file = event.target.files[0];
            if (!file) return;

            // Show loading
            const resultDiv = document.getElementById('resume_result');
            resultDiv.innerHTML = '<div class="loading">🤖 AI is parsing your resume... Please wait...</div>';
            resultDiv.classList.add('show');

            const reader = new FileReader();
            reader.onload = async function(e) {
                const fileData = e.target.result;
                
                try {
                    const response = await fetch('/api/parse-resume', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ file: fileData })
                    });

                    const result = await response.json();
                    
                    if (result.success) {
                        // Auto-fill form fields
                        document.getElementById('candidate_name').value = result.parsed_data.name || '';
                        document.getElementById('candidate_email').value = result.parsed_data.email || '';
                        document.getElementById('candidate_phone').value = result.parsed_data.phone || '';
                        document.getElementById('candidate_education').value = result.parsed_data.education || '';
                        document.getElementById('candidate_experience').value = result.parsed_data.experience || '';
                        document.getElementById('resume_text').value = result.parsed_data.resume_text || '';
                        
                        parsedResumeText = result.parsed_data.resume_text;

                        // Show success message
                        resultDiv.innerHTML = `
                            <h3>✅ Resume Parsed Successfully!</h3>
                            <div class="info-box">
                                <p><span class="info-label">Name:</span> ${result.parsed_data.name || 'Not found'}</p>
                                <p><span class="info-label">Email:</span> ${result.parsed_data.email || 'Not found'}</p>
                                <p><span class="info-label">Phone:</span> ${result.parsed_data.phone || 'Not found'}</p>
                                <p><span class="info-label">Experience:</span> ${result.parsed_data.experience || 'Not found'}</p>
                            </div>
                            <p style="color: #667eea; margin-top: 10px;">All fields have been auto-filled! Click "AI Screen & Analyze" to continue.</p>
                        `;
                    } else {
                        resultDiv.innerHTML = '<p style="color: red;">❌ Error parsing resume. Please paste text manually.</p>';
                    }
                } catch (error) {
                    resultDiv.innerHTML = '<p style="color: red;">❌ Error processing file. Please try again.</p>';
                }
            };
            reader.readAsDataURL(file);
        }

        async function screenResume(e) {
            e.preventDefault();
            
            const resultDiv = document.getElementById('resume_result');
            resultDiv.innerHTML = '<div class="loading">🤖 AI is analyzing resume... Calculating scores...</div>';
            resultDiv.classList.add('show');

            const data = {
                name: document.getElementById('candidate_name').value,
                email: document.getElementById('candidate_email').value,
                phone: document.getElementById('candidate_phone').value,
                education: document.getElementById('candidate_education').value,
                experience: document.getElementById('candidate_experience').value,
                resume_text: document.getElementById('resume_text').value
            };

            const response = await fetch('/api/screen-resume', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            });

            const result = await response.json();
            
            let scoreClass = 'score-low';
            if (result.result.score >= 70) scoreClass = 'score-high';
            else if (result.result.score >= 50) scoreClass = 'score-medium';

            // Build skills by category HTML
            let skillsHTML = '';
            if (result.result.skills_by_category) {
                for (const [category, skills] of Object.entries(result.result.skills_by_category)) {
                    skillsHTML += `
                        <div class="category-section">
                            <div class="category-title">${category.replace('_', ' ')}</div>
                            ${skills.map(skill => `<span class="skill-tag">${skill}</span>`).join('')}
                        </div>
                    `;
                }
            }

            resultDiv.innerHTML = `
                <h3>🎯 AI Screening Result</h3>
                <div class="score-badge ${scoreClass}">Score: ${result.result.score}/100</div>
                <p style="margin-top: 15px;"><strong>Status:</strong> ${result.result.status}</p>
                <p><strong>Feedback:</strong> ${result.result.feedback}</p>
                
                <div class="info-box">
                    <p><span class="info-label">📚 Education:</span> ${result.result.education}</p>
                    <p><span class="info-label">💼 Experience:</span> ${result.result.experience}</p>
                    <p><span class="info-label">🎯 Total Skills Found:</span> ${result.result.matched_skills.length}</p>
                </div>

                <h4 style="margin-top: 20px; color: #667eea;">📊 Skills Breakdown by Category:</h4>
                ${skillsHTML || '<p>No categorized skills found</p>'}
            `;
            resultDiv.classList.add('show');
            
            // Don't reset form to keep the data
        }

        async function addEmployee(e) {
            e.preventDefault();
            const data = {
                name: document.getElementById('emp_name').value,
                email: document.getElementById('emp_email').value,
                position: document.getElementById('emp_position').value,
                department: document.getElementById('emp_department').value
            };

            const response = await fetch('/api/add-employee', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            });

            const result = await response.json();
            const resultDiv = document.getElementById('employee_result');
            resultDiv.innerHTML = `<h3>✅ Employee Added Successfully!</h3>
                <p><strong>Name:</strong> ${result.employee.name}</p>
                <p><strong>Position:</strong> ${result.employee.position}</p>`;
            resultDiv.classList.add('show');
            e.target.reset();
        }

        async function submitLeave(e) {
            e.preventDefault();
            const data = {
                employee_name: document.getElementById('leave_emp_name').value,
                reason: document.getElementById('leave_reason').value,
                days: parseInt(document.getElementById('leave_days').value),
                from_date: document.getElementById('leave_from').value,
                to_date: document.getElementById('leave_to').value
            };

            const response = await fetch('/api/leave-request', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            });

            const result = await response.json();
            const resultDiv = document.getElementById('leave_result');
            const predClass = result.prediction.prediction === 'Approved' ? 'approved' : 'review';
            
            resultDiv.innerHTML = `
                <h3>AI Prediction Result</h3>
                <div class="prediction ${predClass}">
                    ${result.prediction.prediction} (Confidence: ${result.prediction.confidence}%)
                </div>
            `;
            resultDiv.classList.add('show');
            e.target.reset();
        }

        async function markAttendance(e) {
            e.preventDefault();
            const data = {
                employee_name: document.getElementById('att_emp_name').value,
                status: document.getElementById('att_status').value
            };

            const response = await fetch('/api/mark-attendance', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            });

            const result = await response.json();
            const resultDiv = document.getElementById('attendance_result');
            resultDiv.innerHTML = `<h3>✅ Attendance Marked!</h3>
                <p><strong>Employee:</strong> ${result.attendance.employee_name}</p>
                <p><strong>Status:</strong> ${result.attendance.status}</p>`;
            resultDiv.classList.add('show');
            e.target.reset();
        }

        async function loadRecords() {
            const [empRes, leaveRes, attRes] = await Promise.all([
                fetch('/api/employees'),
                fetch('/api/leave-requests'),
                fetch('/api/attendance')
            ]);

            const employees = await empRes.json();
            const leaves = await leaveRes.json();
            const attendance = await attRes.json();

            document.getElementById('employees_list').innerHTML = employees.employees.length > 0 
                ? employees.employees.map(e => `
                    <div class="list-item">
                        <strong>${e.name}</strong> - ${e.position || 'N/A'} (${e.department || e.email})
                    </div>
                `).join('') : '<p>No employees yet</p>';

            document.getElementById('leaves_list').innerHTML = leaves.leave_requests.length > 0
                ? leaves.leave_requests.map(l => `
                    <div class="list-item">
                        <strong>${l.employee_name}</strong> - ${l.reason} (${l.days} days)
                        <br>Prediction: ${l.prediction.prediction}
                    </div>
                `).join('') : '<p>No leave requests yet</p>';

            document.getElementById('attendance_list').innerHTML = attendance.attendance.length > 0
                ? attendance.attendance.map(a => `
                    <div class="list-item">
                        <strong>${a.employee_name}</strong> - ${a.status} (${a.date})
                    </div>
                `).join('') : '<p>No attendance records yet</p>';
        }
    </script>
</body>
</html>
'''

if __name__ == '__main__':
    app.run(debug=True, port=5000)