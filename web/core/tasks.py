from celery import shared_task
import pandas as pd
from .models import Customer, Loan
from .utils import nearest_lakh, calculate_emi
from datetime import datetime
@shared_task
def ingest_excel_data(customers_path='/mnt/data/customer_data.xlsx', loans_path='/mnt/data/loan_data.xlsx'):
    try:
        dfc = pd.read_excel(customers_path)
    except Exception as e:
        return f'customers not found: {e}'
    for _, row in dfc.fillna('').iterrows():
        try:
            salary = row.get('monthly_salary') or row.get('monthly_income') or 0
            salary = int(salary) if salary != '' else 0
            approved_limit = nearest_lakh(36 * salary)
            cust_vals = {
                'first_name': row.get('first_name') or '',
                'last_name': row.get('last_name') or '',
                'monthly_income': salary,
                'approved_limit': approved_limit,
                'current_debt': float(row.get('current_debt') or 0)
            }
            Customer.objects.update_or_create(phone_number=str(row.get('phone_number') or ''), defaults=cust_vals)
        except Exception:
            continue
    try:
        dfl = pd.read_excel(loans_path)
    except Exception as e:
        return f'loans not found: {e}'
    for _, row in dfl.fillna('').iterrows():
        try:
            cust_id = row.get('customer id') or row.get('customer_id')
            if not cust_id:
                continue
            customer = Customer.objects.filter(customer_id=int(cust_id)).first()
            if not customer:
                continue
            loan_amount = float(row.get('loan amount') or row.get('loan_amount') or 0)
            tenure = int(row.get('tenure') or 0)
            rate = float(row.get('interest rate') or row.get('interest_rate') or 0)
            emi = calculate_emi(loan_amount, rate, tenure)
            sd = row.get('start date') or row.get('start_date') or None
            ed = row.get('end date') or row.get('end_date') or None
            def parse_date(v):
                if isinstance(v, datetime):
                    return v.date()
                try:
                    return pd.to_datetime(v).date()
                except:
                    return None
            Loan.objects.create(
                customer=customer,
                loan_amount=loan_amount,
                tenure=tenure,
                interest_rate=rate,
                monthly_installment=emi,
                emis_paid_on_time=int(row.get('EMIs paid on time') or row.get('emis_paid_on_time') or 0),
                start_date=parse_date(sd),
                end_date=parse_date(ed)
            )
        except Exception:
            continue
    return 'ingestion complete'
