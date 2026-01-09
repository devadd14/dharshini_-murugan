import streamlit as st
import google.generativeai as genai
import smtplib
import ssl
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# --- 1. CONFIGURATION ---
genai.configure(api_key="AIzaSyBhWYLP-9XhUQ9ZlBXWD7--7Q8iH7MGTkg")
model = genai.GenerativeModel('gemini-2.5-flash')
DB_FILE = "student_requests.txt"

# !!! IMPORTANT !!!
# Deploy pannathum intha URL-ah unga actual website URL-ku mathunga (eg: https://my-app.streamlit.app)
# Localhost-la check panna "http://localhost:8501" nu vechukonga
BASE_URL = "http://localhost:8501" 

# --- 2. DATABASE FUNCTIONS ---
def update_record(roll_no, status, name="", reason="", mail_content=""):
    lines = []
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            lines = f.readlines()
    
    found = False
    new_lines = []
    for line in lines:
        if line.startswith(f"{roll_no}|"):
            parts = line.strip().split("|")
            current_status = parts[1]
            
            # Status upgrade logic: SENT -> OPENED -> APPROVED
            if current_status == "APPROVED":
                new_status = "APPROVED"
            elif current_status == "OPENED" and status == "SENT":
                new_status = "OPENED"
            else:
                new_status = status
            
            n = name if name else parts[2]
            r = reason if reason else parts[3]
            m = mail_content.replace("\n", " [BR] ") if mail_content else parts[4]
            new_lines.append(f"{roll_no}|{new_status}|{n}|{r}|{m}\n")
            found = True
        else:
            new_lines.append(line)
    
    if not found:
        m_clean = mail_content.replace("\n", " [BR] ")
        new_lines.append(f"{roll_no}|{status}|{name}|{reason}|{m_clean}\n")
        
    with open(DB_FILE, "w") as f:
        f.writelines(new_lines)

def get_record(roll_no):
    if not os.path.exists(DB_FILE): return None
    with open(DB_FILE, "r") as f:
        for line in f:
            if line.startswith(f"{roll_no}|"):
                parts = line.strip().split("|")
                return {"status": parts[1], "name": parts[2], "reason": parts[3], "mail": parts[4].replace(" [BR] ", "\n")}
    return None

# --- 3. EMAIL SENDING LOGIC ---
def send_html_email(sender, password, receiver, subject, body, roll_no):
    try:
        msg = MIMEMultipart()
        msg['From'] = sender
        msg['To'] = receiver
        msg['Subject'] = subject

        approval_link = f"{BASE_URL}/?id={roll_no}"
        # Tracking image URL
        pixel_url = f"{BASE_URL}/?open_id={roll_no}"
        
        html_body = body.replace('\n', '<br>')

        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;">
                <div style="background-color: white; padding: 30px; border-radius: 15px; border: 1px solid #ddd; max-width: 600px; margin: auto;">
                    <h2 style="color: #333;">New Request</h2>
                    <p style="font-size: 16px; color: #555;">{html_body}</p>
                    <br>
                    <a href="{approval_link}" 
                       style="background-color: #28a745; color: white; padding: 15px 25px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                       Click Here to Approve
                    </a>
                    <p style="font-size: 11px; color: #aaa; margin-top: 30px;">This mail is tracked to verify the recipient has opened it.</p>
                </div>
                <img src="{pixel_url}" width="1" height="1" style="display:none;">
            </body>
        </html>
        """
        msg.attach(MIMEText(html_content, 'html'))
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender, password)
            server.send_message(msg)
        return True
    except Exception as e:
        st.error(f"Error: {e}")
        return False

# --- 4. STREAMLIT APP UI ---
st.set_page_config(page_title="EduMail", page_icon="🎓")

# CHECKING URL PARAMETERS
params = st.query_params

# A. HIDDEN TRACKING PIXEL LOGIC
if "open_id" in params:
    oid = params["open_id"]
    update_record(oid, "OPENED")
    st.write("Tracking...") # Minimal text
    st.stop()

# B. PROFESSOR PORTAL (AFTER CLICKING APPROVE)
if "id" in params:
    pid = params["id"]
    update_record(pid, "OPENED") # Click pannale 'Opened' status update aagum
    
    st.title("✅ Thank You!")
    st.subheader("The request has been reviewed.")
    
    data = get_record(pid)
    if data:
        st.write(f"**From:** {data['name']} (ID: {pid})")
        if data["status"] == "APPROVED":
            st.success("You have successfully approved this request.")
        else:
            if st.button("Confirm Approval", type="primary"):
                update_record(pid, "APPROVED")
                st.success("The student will be notified that you have approved the request.")
                st.balloons()
    else:
        st.error("Invalid ID.")
    st.stop()

# C. STUDENT VIEW
st.title("🎓 EduMail Connect")

with st.sidebar:
    st.header("🔑 Your Credentials")
    user_mail = st.text_input("Your Gmail Address")
    user_pass = st.text_input("App Password", type="password")

tab1, tab2 = st.tabs(["📝 Create Request", "📊 Status Tracker"])

with tab1:
    col1, col2 = st.columns(2)
    name = col1.text_input("Your Name")
    roll = col2.text_input("Roll Number")
    reason = st.text_area("Reason for request")

    if st.button("Generate Mail Draft"):
        if name and roll and reason:
            prompt = f"Write a formal academic email from {name} (Roll: {roll}) to a Professor. Context: {reason}."
            st.session_state['draft'] = model.generate_content(prompt).text
        else:
            st.error("Please fill all details.")

    if 'draft' in st.session_state:
        edited = st.text_area("Finalize Content:", value=st.session_state['draft'], height=200)
        p_email = st.text_input("Professor's Email")
        
        if st.button("Send To Professor"):
            if not user_mail or not user_pass or not p_email:
                st.error("Missing credentials!")
            else:
                if send_html_email(user_mail, user_pass, p_email, f"New Request from {name}", edited, roll):
                    update_record(roll, "SENT", name, reason, edited)
                    st.success("Email sent! You can now track status in the next tab.")
                else:
                    st.error("Failed to send.")

with tab2:
    st.subheader("Live Status Tracker")
    track_id = st.text_input("Enter your Roll Number:")
    if track_id:
        res = get_record(track_id)
        if res:
            status = res['status']
            if status == "SENT":
                st.warning("📩 **Status: SENT** (Professor has not opened the email yet)")
            elif status == "OPENED":
                st.info("🔵 **Status: OPENED** (Professor has opened and viewed your email!)")
            elif status == "APPROVED":
                st.success("✅ **Status: APPROVED** (The Professor has approved your request!)")
        else:
            st.info("No record found.")