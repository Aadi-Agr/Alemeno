from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Customer, Loan
from .serializers import RegisterSerializer, LoanRequestSerializer
from .utils import nearest_lakh, calculate_emi
from django.shortcuts import get_object_or_404
from django.db.models import Sum
from datetime import date, timedelta

def compute_credit_score(customer: Customer):
    loans = customer.loans.all()
    current_loans_sum = loans.aggregate(total=Sum('loan_amount'))['total'] or 0
    if current_loans_sum > customer.approved_limit:
        return 0
    score = 50
    total_emis = loans.aggregate(total=Sum('tenure'))['total'] or 0
    ontime = loans.aggregate(total=Sum('emis_paid_on_time'))['total'] or 0
    if total_emis > 0:
        score += int((ontime / total_emis) * 20)
    n_loans = loans.count()
    score -= max(0, (n_loans - 2) * 3)
    this_year = date.today().year
    recent = loans.filter(start_date__year=this_year).count()
    score -= recent * 2
    if customer.approved_limit > 0:
        vol = (current_loans_sum / customer.approved_limit) * 20
        score -= int(vol)
    score = max(0, min(100, score))
    return score

class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        approved_limit = nearest_lakh(36 * data['monthly_income'])
        customer = Customer.objects.create(
            first_name=data['first_name'],
            last_name=data['last_name'],
            age=data['age'],
            monthly_income=data['monthly_income'],
            phone_number=data['phone_number'],
            approved_limit=approved_limit
        )
        return Response({
            'customer_id': customer.customer_id,
            'name': f"{customer.first_name} {customer.last_name}",
            'age': customer.age,
            'monthly_income': customer.monthly_income,
            'approved_limit': customer.approved_limit,
            'phone_number': customer.phone_number
        }, status=status.HTTP_201_CREATED)

class CheckEligibilityView(APIView):
    def post(self, request):
        serializer = LoanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        customer = get_object_or_404(Customer, customer_id=data['customer_id'])
        score = compute_credit_score(customer)
        total_emi = sum([loan.monthly_installment for loan in customer.loans.all()])
        if total_emi > 0.5 * customer.monthly_income:
            return Response({
                'customer_id': customer.customer_id,
                'approval': False,
                'interest_rate': data['interest_rate'],
                'corrected_interest_rate': data['interest_rate'],
                'tenure': data['tenure'],
                'monthly_installment': None,
                'message': 'Total EMIs > 50% of monthly income'
            }, status=status.HTTP_200_OK)
        approved = False
        corrected_rate = data['interest_rate']
        if score > 50:
            approved = True
        elif 30 < score <= 50:
            if data['interest_rate'] > 12:
                approved = True
            else:
                corrected_rate = 12.0
                approved = False
        elif 10 < score <= 30:
            if data['interest_rate'] > 16:
                approved = True
            else:
                corrected_rate = 16.0
                approved = False
        else:
            approved = False
        emi = calculate_emi(data['loan_amount'], corrected_rate, data['tenure'])
        return Response({
            'customer_id': customer.customer_id,
            'approval': approved,
            'interest_rate': data['interest_rate'],
            'corrected_interest_rate': corrected_rate,
            'tenure': data['tenure'],
            'monthly_installment': round(emi,2)
        }, status=status.HTTP_200_OK)

class CreateLoanView(APIView):
    def post(self, request):
        serializer = LoanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        customer = get_object_or_404(Customer, customer_id=data['customer_id'])
        # reuse eligibility logic
        elig = CheckEligibilityView()
        resp = elig.post(request)
        body = resp.data
        if not body.get('approval', False):
            return Response({
                'loan_id': None,
                'customer_id': customer.customer_id,
                'loan_approved': False,
                'message': body.get('message', 'Not approved'),
                'monthly_installment': body.get('monthly_installment')
            }, status=status.HTTP_200_OK)
        emi = body['monthly_installment']
        loan = Loan.objects.create(
            customer=customer,
            loan_amount=data['loan_amount'],
            tenure=data['tenure'],
            interest_rate=body['corrected_interest_rate'],
            monthly_installment=emi,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=30*data['tenure'])
        )
        customer.current_debt = (customer.current_debt or 0) + data['loan_amount']
        customer.save()
        return Response({
            'loan_id': loan.loan_id,
            'customer_id': customer.customer_id,
            'loan_approved': True,
            'message': 'Loan approved and created',
            'monthly_installment': round(emi,2)
        }, status=status.HTTP_201_CREATED)

class ViewLoanView(APIView):
    def get(self, request, loan_id):
        loan = get_object_or_404(Loan, loan_id=loan_id)
        data = {
            'loan_id': loan.loan_id,
            'customer': {
                'id': loan.customer.customer_id,
                'first_name': loan.customer.first_name,
                'last_name': loan.customer.last_name,
                'phone_number': loan.customer.phone_number,
                'age': loan.customer.age
            },
            'loan_amount': loan.loan_amount,
            'interest_rate': loan.interest_rate,
            'monthly_installment': loan.monthly_installment,
            'tenure': loan.tenure
        }
        return Response(data, status=status.HTTP_200_OK)

class ViewLoansByCustomer(APIView):
    def get(self, request, customer_id):
        customer = get_object_or_404(Customer, customer_id=customer_id)
        loans = customer.loans.all()
        items = []
        for loan in loans:
            repayments_left = max(0, loan.tenure - (loan.emis_paid_on_time or 0))
            items.append({
                'loan_id': loan.loan_id,
                'loan_amount': loan.loan_amount,
                'interest_rate': loan.interest_rate,
                'monthly_installment': loan.monthly_installment,
                'repayments_left': repayments_left
            })
        return Response(items, status=status.HTTP_200_OK)
