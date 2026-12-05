import sys
sys.path.insert(0, 'chatbot/src')
from jiit_chatbot.text_to_sql.sql_validator import _has_company_filter
import sqlglot

sql1 = "SELECT student_name, company_name FROM public.job_placed_students WHERE student_name ILIKE '%Test%'"
root1 = sqlglot.parse_one(sql1, dialect='postgres')
print('student_name filter:', _has_company_filter(root1))

sql2 = "SELECT student_name, company_name FROM public.job_placed_students WHERE company_name ILIKE '%Amazon%'"
root2 = sqlglot.parse_one(sql2, dialect='postgres')
print('company_name filter:', _has_company_filter(root2))

sql3 = "SELECT COUNT(DISTINCT student_roll_no) FROM public.job_placed_students"
root3 = sqlglot.parse_one(sql3, dialect='postgres')
print('no filter at all:', _has_company_filter(root3))
