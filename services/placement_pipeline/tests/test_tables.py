"""Table extraction pinned to real corpus emails.

Every excerpt below is copied verbatim from a message in the
``gmailmessages`` corpus (hard-wrapped rows, vertical one-cell-per-line
tables, markdown-bold headers, email-first layouts, headerless blocks).

Inputs are passed through ``prepare_body`` exactly like the pipeline does.
"""

from placement_pipeline.normalize import prepare_body
from placement_pipeline.tables import extract_students


def _rows(text: str):
    return extract_students(prepare_body(text)).rows


# ------------------------------------------------------------ infosys (wrap) --

INFOSYS = """\
S.No. Enrollment No. Candidate Name Branch Candidate Email  Role Offered
University
1 22803023 Raghuvansh  Rastogi CSE raghuvansh.siddharth004@gmail.com Digital
Specialist Engineer (Trainee) JIIT, Noida
2 23103152 SUYASH VISHNOI ECE suyash.vishnoi13@gmail.com Digital
Specialist Engineer (Trainee) JIIT, Noida"""


def test_infosys_hard_wrapped_header_and_role():
    rows = _rows(INFOSYS)
    assert len(rows) == 2
    first, second = rows
    assert first.serial == 1
    assert first.roll_no == "22803023"
    assert first.raw_name == "Raghuvansh Rastogi"
    assert first.name == "Raghuvansh Rastogi"   # whitespace collapsed, raw kept
    assert first.branch == "CSE"
    assert first.email == "raghuvansh.siddharth004@gmail.com"
    # wrapped role cells rejoin into the full phrase
    assert first.role == "Digital Specialist Engineer (Trainee)"
    assert first.college and "JIIT" in first.college and "Noida" in first.college
    assert second.raw_name == "SUYASH VISHNOI"
    assert second.name == "Suyash Vishnoi"


# ------------------------------------------------------- caelius (superset id) --

CAELIUS = """\
S.No. Superset Id Name Roll No Program Course College
1 7575809 HARSH RAJ 231B128 B.Tech CSE JUET"""


def test_caelius_superset_id_is_not_a_roll_or_name():
    rows = _rows(CAELIUS)
    assert len(rows) == 1
    row = rows[0]
    assert row.serial == 1
    assert row.roll_no == "231B128"          # 7-digit 7575809 must not win
    assert row.raw_name == "HARSH RAJ"
    assert row.name == "Harsh Raj"
    assert row.program == "B.Tech"
    assert row.branch == "CSE"
    assert row.college == "JUET"


# ------------------------------------------------- debarring (lab code + mail) --

DEBARRING = """\
2 9923102038 SHIVAM KASHYAP J128 B.T ECE-CS
shivamkashyap0204@icloud.com
4 22102123 DEVESH KUMAR JIIT B.T ECE Not
Submitted the Email ID"""


def test_lab_code_cell_does_not_poison_the_name():
    rows = _rows(DEBARRING)
    assert len(rows) == 2
    first = rows[0]
    assert first.roll_no == "9923102038"
    assert first.raw_name == "SHIVAM KASHYAP"     # "J128" dropped, "B.T" is degree
    assert first.name == "Shivam Kashyap"
    assert first.branch == "ECE-CS"
    assert first.program == "B.T"
    assert first.email == "shivamkashyap0204@icloud.com"


def test_not_submitted_status_span():
    rows = _rows(DEBARRING)
    second = rows[1]
    assert second.roll_no == "22102123"
    assert second.name == "Devesh Kumar"
    assert second.status == "Not Submitted the Email ID"


# ---------------------------------------- hackwithinfy (lower-cased names) -----

HACKWITHINFY = """\
193 ronak6386@gmail.com ronak koul moza 23103126 B.Tech JIIT
638 rudrapartap403@gmail.com Rudra pratap nain 9923103192 B.Tech J128"""


def test_lower_case_names_are_names_not_prose():
    rows = _rows(HACKWITHINFY)
    assert len(rows) == 2
    assert rows[0].raw_name == "ronak koul moza"
    assert rows[0].name == "Ronak Koul Moza"
    assert rows[0].roll_no == "23103126"
    assert rows[1].name == "Rudra Pratap Nain"
    assert rows[1].roll_no == "9923103192"


# ------------------------------------------------------------ hyperdart roll-per-line --

HYPERDART = """\
 *Winner:*  *Kaiser*

9923102071

HIMANSHU KUMAR

B.Tech

ECE-CS

JIIT, Noida

9923102082

DHIRENDER

B.Tech

ECE-CS

JIIT, Noida


*1st Runner-Up: TaskForce *

9923103228

SUJAL BANSAL

B.Tech

CSE

JIIT, Noida"""


def test_serial_less_roll_per_line_rows_and_soft_section_labels():
    rows = _rows(HYPERDART)
    assert len(rows) == 3
    assert [r.roll_no for r in rows] == ["9923102071", "9923102082", "9923103228"]
    assert rows[0].name == "Himanshu Kumar"
    assert rows[0].branch == "ECE-CS"
    assert rows[0].section == "Winner:  Kaiser"
    assert rows[2].name == "Sujal Bansal"
    assert rows[2].section == "1st Runner-Up: TaskForce"


# -------------------------------------------------- cisco-2027 (plain vertical) --

CISCO_PPO = """\
Name
College Name
Degree
Branch
YOP
Role
Category
Offer Type (FTE / Internship)
Yash Kumar Singh Singh
Jaypee Institute of Information Technology
B.Tech (Bachelor of Technology)
Computer Science and Engineering
2027
Software Engineer
1
Intern + FTE"""


def test_plain_vertical_header_positions_map_to_columns():
    rows = _rows(CISCO_PPO)
    assert len(rows) == 1
    row = rows[0]
    assert row.raw_name == "Yash Kumar Singh Singh"
    assert row.college == "Jaypee Institute of Information Technology"
    assert row.program == "B.Tech (Bachelor of Technology)"
    assert row.branch == "Computer Science and Engineering"
    # role comes from its own header column, not from leftover cells
    assert row.role == "Software Engineer"


# ------------------------------------------- code-with-cisco (bold + period) ----

CISCO_BOLD = """\
*Name*

*Degree*

*Branch*

*Roll No. *

*BU*

*Role*

*Offer Type*
Himanshu Rawat
B.Tech (Bachelor of Technology)
Computer Science Engineering (CSE)
9923103068

Global Supply Chain

Software Engineer

Spring internship + Full Time"""


def test_bold_vertical_header_with_trailing_period_label():
    rows = _rows(CISCO_BOLD)
    assert len(rows) == 1
    row = rows[0]
    assert row.roll_no == "9923103068"
    assert row.name == "Himanshu Rawat"
    assert row.program == "B.Tech (Bachelor of Technology)"
    assert row.branch == "Computer Science Engineering (CSE)"
    assert row.role == "Software Engineer"


# ------------------------------------------------------- paypal (bold + blank) --

PAYPAL = """\
*S NO*

*Full Name*

*Last Name*

*Email address*

*University Name*

*PPO* *STATUS*

1

Samarpreet

Singh

samarpreet2809@gmail.com

Jaypee Institute Of Information Technology

Hire"""


def test_paypal_vertical_joins_first_and_last_name():
    rows = _rows(PAYPAL)
    assert len(rows) == 1
    row = rows[0]
    assert row.serial == 1
    assert row.raw_name == "Samarpreet Singh"
    assert row.name == "Samarpreet Singh"
    assert row.email == "samarpreet2809@gmail.com"
    assert row.college == "Jaypee Institute Of Information Technology"
    assert row.status == "Hire"


# ------------------------------------------------ chetan (email-first layout) --

CHETAN = """\
Sr. No. Email Full Name  Course Preferred Internship/PPO Role
1 Aryaofficial.sharma@gmail.com Arya sharma BCA Assistant Manager Intern -
Business Development
3 tanisha681216@gmail.com Tanisha Srivastava B.Tech CSE Assistant Manager
Intern - Business Development"""


def test_email_first_layout_finds_name_after_the_address():
    rows = _rows(CHETAN)
    assert len(rows) == 2
    first = rows[0]
    assert first.serial == 1
    assert first.email == "Aryaofficial.sharma@gmail.com"
    assert first.raw_name == "Arya sharma"
    assert first.program == "BCA"
    assert first.role == "Assistant Manager Intern - Business Development"
    third = rows[1]
    assert third.program == "B.Tech"
    assert third.branch == "CSE"


# ------------------------------------------------------- amazon (headerless) ----

AMAZON = """\
1 22803009 Harleen Kaur selected CSE harleenksps@gmail.com JIIT
3 23103323 Anshumaan Tiwari selected through Hackon CSE
tiw.anshumaan21@gmail.com JIIT"""


def test_headerless_block_status_spans_wrapped_cells():
    rows = _rows(AMAZON)
    assert len(rows) == 2
    assert rows[0].status == "selected"
    assert rows[0].college == "JIIT"
    assert rows[1].name == "Anshumaan Tiwari"
    assert rows[1].status == "selected through Hackon"
    assert rows[1].email == "tiw.anshumaan21@gmail.com"


# ------------------------------------------------------------ rejection cases --

def test_prose_sentence_with_roll_and_email_is_not_a_table():
    prose = (
        "18002656038 (United States) or drop an email to "
        "mettl-support@mercer.com. Please mention specifically that you are "
        "a student of our university."
    )
    assert _rows(prose) == []


def test_pure_prose_email_yields_no_rows():
    prose = (
        "Dear Students,\n\nThe placement drive has been rescheduled to "
        "Monday. Kindly reach the auditorium by 9 AM.\n\nRegards,\nT&P Cell"
    )
    assert _rows(prose) == []


def test_duplicate_roll_is_counted_once():
    dup = """\
1 22803009 Harleen Kaur selected CSE harleenksps@gmail.com JIIT
2 22803009 Harleen Kaur selected CSE harleenksps@gmail.com JIIT"""
    assert len(_rows(dup)) == 1


def test_section_label_marks_status_for_plain_rows():
    text = """\
SELECTED FOR QUALIFIER ROUND 2
1 22803009 Harleen Kaur CSE harleenksps@gmail.com JIIT"""
    rows = _rows(text)
    assert len(rows) == 1
    assert rows[0].status == "SELECTED FOR QUALIFIER ROUND 2"
    assert rows[0].section == "SELECTED FOR QUALIFIER ROUND 2"


def test_windows_line_endings_are_handled():
    assert len(_rows(CAELIUS.replace("\n", "\r\n"))) == 1


# ----------------------------------------------- hackwithinfy (status tables) --

# A section heading + a one-line multi-column header must NOT be claimed as
# a vertical (one-cell-per-line) table: that mis-split wrapped records and
# silently dropped rows (corpus: serial 107 of the 2026 pending list).
PENDING_WRAPPED = """\
List of Students' status of pending Interviews as on 24 June 2026:

S.No. Candidate Name user_email Enrollment No. Campus

1 Aviral Nausran aviralnausran@gmail.com 9923102081 JIIT,
Noida
2 Aman Gupta amanguptax@gmail.com 23103421 JIIT,
Noida
"""


def test_section_title_and_horizontal_header_stay_a_horizontal_table():
    rows = _rows(PENDING_WRAPPED)
    assert len(rows) == 2
    assert rows[0].serial == 1
    assert rows[0].roll_no == "9923102081"
    assert rows[0].raw_name == "Aviral Nausran"
    # the heading labels the rows but its trailing ':' marks it as a
    # section title — it must never surface as a status value
    assert rows[0].status is None
    assert rows[0].section and "pending" in rows[0].section


def test_serials_beyond_999_still_start_rows():
    text = (
        "S.No. Candidate Name Candidate Email Enrollment no. Campus\n"
        "1043 Ananya Verma ananya.v@x.com 23104043 JIIT, Noida\n"
    )
    rows = _rows(text)
    assert len(rows) == 1
    assert rows[0].serial == 1043
    assert rows[0].roll_no == "23104043"


STATUS_SPLIT = """\
S.No. Candidate Name Candidate Email Final Interview Result/Status Shortlisted
For Role Of Enrollment no. Campus
1 Madan Gopal Jha madanjha2468@gmail.com SELECTED Digital Specialist
Engineer (Trainee) 22803018 JIIT, Noida
2 Shaurya Goyal shauryagoyal1404@gmail.com NO_SHOW NA 9923103164 JIIT,
Noida
3 Kajal Kumari kajal345rajput@gmail.com REJECTED NA 8825501013
JU-Anoopshahr
"""


def test_status_word_leading_splits_the_role_tail():
    rows = _rows(STATUS_SPLIT)
    assert len(rows) == 3
    # "SELECTED Digital Specialist Engineer (Trainee)": status word first,
    # the role tail lands in the role column
    first = rows[0]
    assert first.status == "SELECTED"
    assert first.role == "Digital Specialist Engineer (Trainee)"
    assert first.roll_no == "22803018"


def test_status_tokens_are_never_the_role_column():
    rows = _rows(STATUS_SPLIT)
    # "NO_SHOW NA" / "REJECTED NA" are statuses; and a wrapped campus tail
    # behind the roll ("… 8825501013" / "JU-Anoopshahr") is not a role
    assert rows[1].status == "NO_SHOW NA" and rows[1].role is None
    assert rows[2].status == "REJECTED NA" and rows[2].role is None


# ----------------------------- hackwithinfy (designation in Result/Status) ---

# Verbatim from "Fwd: HackWithInfy 2026 -Batch 2027 - Selection Status on
# 31 August 2026". The column is headed *Final Interview Result/Status* yet
# for the selected students it carries the DESIGNATION, there is no role
# header at all, and every row hard-wraps (the roll + campus spill onto
# their own lines). Reading only a ``role`` header — or splitting the record
# at the wrapped roll — threw the designation away, and the read side then
# fell back to the mail-level guess: Dhruv Khanna (23103107) rendered as
# Digital Specialist Engineer although his own row says
# Specialist Programmer - L1.
HACKWITHINFY_RESULT_STATUS = """\
S.No. Candidate Name Candidate Email Final Interview Result/Status Enrollment
No. College Name
1 Arjun  Gupta arjun.ag929@gmail.com Specialist Programmer - L1 23103022 JIIT,
Noida
2 Dhruv  Khanna dhruvkhanna021@gmail.com Specialist Programmer - L1
23103107 JIIT,
Noida
3 Saransh  Gupta saranshgupta5559@gmail.com Digital Specialist Engineer
23103158 JIIT, Noida

For the selected candidates, the compensation applicable to each role is as
follows:

*Digital Specialist Engineer (Trainee):* INR 6.25 LPA

4 Shivam  Gupta shivamgupta57542@gmail.com REJECTED 23103050 JIIT, Noida
"""


def test_designation_in_the_result_status_column_is_the_role():
    rows = _rows(HACKWITHINFY_RESULT_STATUS)
    by_roll = {r.roll_no: r for r in rows}
    assert {"23103022", "23103107", "23103158", "23103050"} <= set(by_roll)

    dhruv = by_roll["23103107"]
    assert dhruv.name == "Dhruv Khanna"
    # both halves of the defect: the Result/Status cell holds the role, and
    # the roll wrapped onto its own line must not orphan the row
    assert dhruv.role == "Specialist Programmer - L1"
    assert dhruv.roll_no == "23103107"
    assert dhruv.college and "JIIT" in dhruv.college
    assert by_roll["23103022"].role == "Specialist Programmer - L1"
    assert by_roll["23103158"].role == "Digital Specialist Engineer"


def test_result_status_column_still_reports_rejections_as_status():
    rows = _rows(HACKWITHINFY_RESULT_STATUS)
    rejected = next(r for r in rows if r.roll_no == "23103050")
    assert rejected.status == "REJECTED"
    assert rejected.role is None
