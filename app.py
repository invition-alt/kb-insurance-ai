
import streamlit as st
from openai import OpenAI
import json

st.set_page_config(
    page_title="KB 실손보험 계산기",
    page_icon="🏥",
    layout="centered"
)


def analyze_treatment(description, insurance_type, treatment_type):
    """사용자의 진료 내용을 분석하고 정해진 유형으로 분류하는 함수"""
    client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

    instructions = """
너는 KB손해보험 4세대 실손보험 분석을 보조하는 AI야.
사용자의 진료 내용을 분석하고 반드시 JSON 형식으로 답변해.

다음 항목을 분석해.
1. cause: 진료 원인. 다음 중 하나: 질병, 상해, 확인 필요
2. treatment_category: 진료 유형. 다음 중 하나:
   일반 진료 및 검사, 수술 및 입원, 물리치료 및 재활,
   주사 및 약제, MRI/MRA 검사, 기타, 확인 필요
3. purpose: 치료 목적. 다음 중 하나:
   의사의 진단 및 소견에 따른 치료, 미용 및 외모 개선,
   예방 및 건강증진, 확인 필요
4. visit_type: 진료 형태. 다음 중 하나: 통원, 입원, 확인 필요
5. medical_coverage: 의료비 구분. 다음 중 하나:
   급여, 비급여, 혼합, 확인 필요
6. diagnosis_symptom: 진단명 또는 증상
7. summary: 진료 내용 요약
8. needs_confirmation: 추가 확인이 필요한 정보 목록(문자열 배열)

반드시 지켜야 할 사항:
- 사용자가 말하지 않은 진단명이나 사실을 추측하지 마.
- 불명확한 내용은 '확인 필요'라고 표시해.
- 의료비의 급여·비급여 여부를 알 수 없다면 '확인 필요'로 표시해.
- 질병명만으로 보험금 지급 여부를 판단하지 마.
- 보험금 지급 여부를 확정하지 마.
- 보험금 액수를 계산하거나 임의로 제시하지 마.
- JSON 이외의 설명은 출력하지 마.
"""

    response = client.responses.create(
        model="gpt-4o-mini",
        instructions=instructions,
        input=(
            f"사용자가 선택한 진료 원인: {insurance_type}\n"
            f"사용자가 선택한 진료 형태: {treatment_type}\n"
            f"사용자가 입력한 진료 내용: {description}"
        ),
        text={"format": {"type": "json_object"}}
    )

    return json.loads(response.output_text)


def calculate_special(cost, visits, previous_paid, annual_limit,
                      previous_visits, visit_limit=None):
    """3대 비급여 1회당 공제 및 연간 한도 계산"""
    deductible = max(30000, int(cost * 0.30))
    benefit_per_visit = max(0, cost - deductible)

    remaining_money = max(0, annual_limit - previous_paid)

    if visit_limit is None:
        allowed_visits = visits
    else:
        remaining_visits = max(0, visit_limit - previous_visits)
        allowed_visits = min(visits, remaining_visits)

    calculated = benefit_per_visit * allowed_visits
    benefit = min(calculated, remaining_money)

    return {
        "deductible": deductible,
        "per_visit": benefit_per_visit,
        "allowed_visits": allowed_visits,
        "calculated": calculated,
        "remaining_money": remaining_money,
        "benefit": benefit
    }


st.title("🏥 KB 4세대 실손보험 계산기")
st.caption("급여·비급여·3대 비급여 통합 예상 보험금 계산")

st.info(
    "포트폴리오용 MVP입니다. 실제 보험금은 가입증권, "
    "특약, 누적 지급액 및 보험사 심사에 따라 달라질 수 있습니다."
)

st.header("1. 보험 및 진료 정보")

insurance_type = st.radio(
    "진료 원인",
    ["상해", "질병"],
    horizontal=True
)

treatment_type = st.radio(
    "진료 유형",
    ["통원", "입원"],
    horizontal=True
)


st.divider()
st.header("2. AI 진료 내용 분석")
st.caption(
    "진료 상황을 자연어로 입력하면 AI가 진료 원인과 유형 등을 분류합니다. "
    "분석 결과를 직접 확인하고 수정할 수 있으며 이 결과만으로 보험금 지급 여부가 확정되지는 않습니다."
)

treatment_description = st.text_area(
    "진료 내용 입력",
    placeholder="예: 허리가 아파 정형외과에 갔고 의사 권유로 MRI 검사를 받았습니다. 통원 진료였고 검사비는 비급여 40만 원이었습니다.",
    height=120,
    key="treatment_description"
)

if st.button("AI 진료 내용 분석하기", use_container_width=True):
    if not treatment_description.strip():
        st.warning("진료 내용을 입력해 주세요.")
    elif not st.secrets.get("OPENAI_API_KEY", ""):
        st.error("Streamlit Secrets에 OPENAI_API_KEY가 등록되어 있는지 확인해 주세요.")
    else:
        try:
            with st.spinner("AI가 진료 내용을 분석하고 있습니다..."):
                st.session_state["ai_analysis_result"] = analyze_treatment(
                    treatment_description,
                    insurance_type,
                    treatment_type
                )
        except Exception as e:
            st.error(f"AI 분석 중 오류가 발생했습니다: {e}")

if st.session_state.get("ai_analysis_result"):
    result = st.session_state["ai_analysis_result"]

    st.subheader("AI 진료 내용 분석 결과")
    st.caption("AI가 분석한 내용을 확인하고 실제 진료 내용에 맞게 수정해 주세요.")

    st.write("**① 진료 원인**")
    cause_options = ["질병", "상해", "확인 필요"]
    cause_value = result.get("cause", "확인 필요")
    if cause_value not in cause_options:
        cause_value = "확인 필요"
    confirmed_cause = st.selectbox(
        "진료 원인 확인",
        cause_options,
        index=cause_options.index(cause_value),
        key="confirmed_cause"
    )

    st.write("**② 진료 유형**")
    category_options = [
        "일반 진료 및 검사",
        "수술 및 입원",
        "물리치료 및 재활",
        "주사 및 약제",
        "MRI/MRA 검사",
        "기타",
        "확인 필요"
    ]
    category_value = result.get("treatment_category", "확인 필요")
    if category_value not in category_options:
        category_value = "확인 필요"
    confirmed_category = st.selectbox(
        "진료 유형 확인",
        category_options,
        index=category_options.index(category_value),
        key="confirmed_category"
    )

    st.write("**③ 치료 목적**")
    purpose_options = [
        "의사의 진단 및 소견에 따른 치료",
        "미용 및 외모 개선",
        "예방 및 건강증진",
        "확인 필요"
    ]
    purpose_value = result.get("purpose", "확인 필요")
    if purpose_value not in purpose_options:
        purpose_value = "확인 필요"
    confirmed_purpose = st.selectbox(
        "치료 목적 확인",
        purpose_options,
        index=purpose_options.index(purpose_value),
        key="confirmed_purpose"
    )

    st.write("**④ 진료 형태**")
    visit_options = ["통원", "입원", "확인 필요"]
    visit_value = result.get("visit_type", "확인 필요")
    if visit_value not in visit_options:
        visit_value = "확인 필요"
    confirmed_visit = st.selectbox(
        "진료 형태 확인",
        visit_options,
        index=visit_options.index(visit_value),
        key="confirmed_visit"
    )

    st.write("**⑤ 의료비 구분**")
    coverage_options = ["급여", "비급여", "혼합", "확인 필요"]
    coverage_value = result.get("medical_coverage", "확인 필요")
    if coverage_value not in coverage_options:
        coverage_value = "확인 필요"
    confirmed_coverage = st.selectbox(
        "의료비 구분 확인",
        coverage_options,
        index=coverage_options.index(coverage_value),
        key="confirmed_coverage"
    )

    st.write("**⑥ 진단명 또는 증상**")
    st.write(result.get("diagnosis_symptom", "확인 필요"))

    st.write("**⑦ 진료 내용 요약**")
    st.write(result.get("summary", "확인 필요"))

    st.write("**추가 확인 사항**")
    confirmation_items = result.get("needs_confirmation", [])
    if confirmation_items:
        for item in confirmation_items:
            st.write(f"- {item}")
    else:
        st.write("- 추가 확인 사항이 입력되지 않았습니다.")

    # 사용자가 확인한 진료 형태를 아래 계산 화면에 반영합니다.
    calculation_visit_type = confirmed_visit if confirmed_visit in ["통원", "입원"] else treatment_type
else:
    calculation_visit_type = treatment_type



# AI 분석 결과를 바탕으로 진료 유형별 추가 정보 수집 및 1차 보장 가능성 분류
if st.session_state.get("ai_analysis_result"):
    st.divider()
    st.header("3. 진료 유형별 추가 정보 확인")
    st.caption(
        "AI 분석 결과와 사용자가 수정한 항목을 바탕으로 추가 정보를 입력합니다. "
        "아래 정보는 보장 가능성을 1차로 검토하기 위한 자료이며 보험금 지급을 확정하지 않습니다."
    )

    # 분석 결과가 새로 생성된 경우에도 사용자가 직접 수정한 분류값을 사용합니다.
    selected_category = st.session_state.get(
        "confirmed_category",
        st.session_state["ai_analysis_result"].get("treatment_category", "확인 필요")
    )
    selected_purpose = st.session_state.get(
        "confirmed_purpose",
        st.session_state["ai_analysis_result"].get("purpose", "확인 필요")
    )
    selected_coverage = st.session_state.get(
        "confirmed_coverage",
        st.session_state["ai_analysis_result"].get("medical_coverage", "확인 필요")
    )
    selected_cause = st.session_state.get(
        "confirmed_cause",
        st.session_state["ai_analysis_result"].get("cause", "확인 필요")
    )
    selected_visit = st.session_state.get(
        "confirmed_visit",
        st.session_state["ai_analysis_result"].get("visit_type", "확인 필요")
    )

    additional_diagnosis = st.text_input(
        "진단명 또는 증상 (추가 입력)",
        placeholder="예: 무릎 통증, 요추 추간판 장애",
        key="additional_diagnosis"
    )

    if selected_category == "MRI/MRA 검사":
        st.write("**MRI/MRA 검사 추가 정보**")
        mri_body_part = st.selectbox(
            "검사 부위",
            ["확인 필요", "뇌", "경추", "흉추", "요추", "무릎", "어깨", "복부", "기타"],
            key="mri_body_part"
        )
        mri_history = st.radio(
            "동일 부위 MRI/MRA 검사 이력",
            ["처음 검사", "이전에 동일 부위 검사 이력 있음", "경과 확인을 위한 재검사", "확인 필요"],
            key="mri_history"
        )
        mri_reason = st.text_area(
            "검사를 받은 구체적인 이유 또는 의사 소견",
            placeholder="예: 무릎 통증이 지속되어 의사 권유로 정밀검사를 받음",
            key="mri_reason"
        )

    elif selected_category == "물리치료 및 재활":
        st.write("**물리치료 및 재활 추가 정보**")
        rehab_type = st.selectbox(
            "치료 종류",
            ["확인 필요", "도수치료", "체외충격파", "증식치료", "기타 물리치료"],
            key="rehab_type"
        )
        rehab_reason = st.text_area(
            "치료 목적 및 의사 소견",
            placeholder="예: 통증 완화와 기능 회복을 위해 의사 소견에 따라 치료",
            key="rehab_reason"
        )
        rehab_improvement = st.radio(
            "이전 치료 후 증상 개선 또는 병변 호전 여부",
            ["개선 확인됨", "개선 확인되지 않음", "이번이 첫 치료", "확인 필요"],
            key="rehab_improvement"
        )

    elif selected_category == "주사 및 약제":
        st.write("**주사 및 약제 추가 정보**")
        injection_kind = st.selectbox(
            "주사 또는 약제 종류",
            ["확인 필요", "일반 치료 목적 주사", "항암제·항생제·희귀의약품 관련 주사", "기타"],
            key="injection_kind"
        )
        injection_reason = st.text_area(
            "투여 목적 및 의사 소견",
            placeholder="예: 진단받은 질환의 치료를 위해 의사 처방으로 주사 투여",
            key="injection_reason"
        )

    elif selected_category == "수술 및 입원":
        st.write("**수술 및 입원 추가 정보**")
        surgery_name = st.text_input(
            "수술명 또는 입원 사유",
            placeholder="예: 반월상연골 봉합술 또는 폐렴 치료",
            key="surgery_name"
        )
        surgery_reason = st.text_area(
            "수술 또는 입원 필요성에 대한 의사 소견",
            placeholder="진료기록이나 의사 소견에 기재된 내용을 입력해 주세요.",
            key="surgery_reason"
        )

    elif selected_category == "일반 진료 및 검사":
        st.write("**일반 진료 및 검사 추가 정보**")
        general_exam = st.text_input(
            "진료 또는 검사 항목",
            placeholder="예: 혈액검사, 엑스레이, 진찰",
            key="general_exam"
        )
        general_reason = st.text_area(
            "진료 또는 검사를 받은 이유",
            placeholder="예: 지속적인 복통으로 의사 진료 및 검사를 받음",
            key="general_reason"
        )

    else:
        st.info("진료 유형이 명확하지 않습니다. AI 분석 결과에서 진료 유형을 먼저 수정해 주세요.")

    st.divider()
    st.subheader("4. 보장 가능성 1차 확인")

    if st.button("보장 가능성 확인하기", use_container_width=True):
        missing_items = []

        if selected_cause == "확인 필요":
            missing_items.append("진료 원인(질병 또는 상해)")
        if selected_category in ["확인 필요", "기타"]:
            missing_items.append("구체적인 진료 유형")
        if selected_purpose == "확인 필요":
            missing_items.append("치료 목적")
        if selected_visit == "확인 필요":
            missing_items.append("통원 또는 입원 여부")
        if selected_coverage in ["확인 필요", "혼합"]:
            missing_items.append("급여·비급여 의료비 구분")
        if not additional_diagnosis.strip():
            missing_items.append("진단명 또는 증상")

        if selected_category == "MRI/MRA 검사":
            if st.session_state.get("mri_body_part", "확인 필요") == "확인 필요":
                missing_items.append("MRI/MRA 검사 부위")
            if st.session_state.get("mri_history", "확인 필요") == "확인 필요":
                missing_items.append("동일 부위 검사 이력")
            if not st.session_state.get("mri_reason", "").strip():
                missing_items.append("검사 이유 또는 의사 소견")

        elif selected_category == "물리치료 및 재활":
            if st.session_state.get("rehab_type", "확인 필요") == "확인 필요":
                missing_items.append("구체적인 치료 종류")
            if not st.session_state.get("rehab_reason", "").strip():
                missing_items.append("치료 목적 및 의사 소견")
            if st.session_state.get("rehab_improvement", "확인 필요") == "확인 필요":
                missing_items.append("이전 치료 후 증상 개선 여부")

        elif selected_category == "주사 및 약제":
            if st.session_state.get("injection_kind", "확인 필요") == "확인 필요":
                missing_items.append("주사 또는 약제 종류")
            if not st.session_state.get("injection_reason", "").strip():
                missing_items.append("투여 목적 및 의사 소견")

        elif selected_category == "수술 및 입원":
            if not st.session_state.get("surgery_name", "").strip():
                missing_items.append("수술명 또는 입원 사유")
            if not st.session_state.get("surgery_reason", "").strip():
                missing_items.append("수술 또는 입원 필요성에 대한 의사 소견")

        elif selected_category == "일반 진료 및 검사":
            if not st.session_state.get("general_exam", "").strip():
                missing_items.append("진료 또는 검사 항목")
            if not st.session_state.get("general_reason", "").strip():
                missing_items.append("진료 또는 검사를 받은 이유")

        if selected_purpose in ["미용 및 외모 개선", "예방 및 건강증진"]:
            st.session_state["coverage_screening"] = {
                "status": "보장 제외 가능성 높음",
                "reason": [
                    "입력한 치료 목적이 미용·외모 개선 또는 예방·건강증진으로 분류되었습니다.",
                    "다만 실제 판단은 진료 목적, 의학적 필요성, 약관상 보상 제외 조항 및 계약 조건을 확인해야 합니다."
                ]
            }
        elif missing_items:
            st.session_state["coverage_screening"] = {
                "status": "추가 확인 필요",
                "reason": missing_items
            }
        else:
            st.session_state["coverage_screening"] = {
                "status": "보장 가능성 있음",
                "reason": [
                    "입력된 정보상 의사의 진단·소견에 따른 치료로 분류되었고 필수 확인 항목이 입력되었습니다.",
                    "이는 1차 분류 결과이며 약관상 보상 대상 여부, 면책·제외 사유, 특약 가입 여부 및 보험사 심사를 확인해야 합니다."
                ]
            }

    screening = st.session_state.get("coverage_screening")
    if screening:
        status = screening["status"]
        if status == "보장 가능성 있음":
            st.success(status)
        elif status == "보장 제외 가능성 높음":
            st.error(status)
        else:
            st.warning(status)

        for reason in screening["reason"]:
            st.write(f"- {reason}")

        st.caption(
            "이 결과는 입력 정보에 따른 1차 분류이며 보험금 지급 확정 또는 보험사의 보상 판단을 의미하지 않습니다. "
            "실제 지급 여부는 가입 당시 약관과 가입증권 및 보험사의 심사를 통해 결정됩니다."
        )



st.divider()
st.header("5. 일반 의료비 입력")

st.subheader("급여 의료비")

medical_cost = st.number_input(
    "급여 보장대상 의료비 (원)",
    min_value=0,
    value=100000,
    step=10000
)

st.subheader("일반 비급여 의료비")

non_covered_cost = st.number_input(
    "일반 비급여 보장대상 의료비 (원)",
    min_value=0,
    value=100000,
    step=10000
)

st.caption(
    "일반 비급여에는 도수치료·체외충격파·증식치료, "
    "비급여 주사료, MRI/MRA 비용을 포함하지 마세요."
)

if calculation_visit_type == "통원":

    st.divider()
    st.subheader("4. 통원 정보")

    hospital_type = st.selectbox(
        "의료기관 유형",
        [
            "의원급 의료기관·보건소 등",
            "상급종합병원·종합병원 등"
        ]
    )

    급여한도 = st.number_input(
        "급여 통원 1회당 가입 보장한도 (원)",
        min_value=0,
        max_value=200000,
        value=200000,
        step=10000
    )

    비급여한도 = st.number_input(
        "비급여 통원 1회당 가입 보장한도 (원)",
        min_value=0,
        max_value=200000,
        value=200000,
        step=10000
    )

    previous_visits = st.number_input(
        "기존 비급여 통원 사용 횟수",
        min_value=0,
        value=0,
        step=1
    )

    급여잔여한도 = st.number_input(
        "급여 연간 보장한도 잔액 (원)",
        min_value=0,
        max_value=50000000,
        value=50000000,
        step=100000
    )

    비급여잔여한도 = st.number_input(
        "비급여 연간 보장한도 잔액 (원)",
        min_value=0,
        max_value=50000000,
        value=50000000,
        step=100000
    )

else:

    st.divider()
    st.subheader("4. 입원 정보")

    room_cost = st.number_input(
        "상급병실료 차액 총액 (원)",
        min_value=0,
        value=0,
        step=10000
    )

    hospital_days = st.number_input(
        "총 입원 일수",
        min_value=1,
        value=1,
        step=1
    )

    previous_copay = st.number_input(
        "기존 급여 입원 본인부담금 20% 누적액 (원)",
        min_value=0,
        value=0,
        step=10000
    )

    급여잔여한도 = st.number_input(
        "급여 연간 보장한도 잔액 (원)",
        min_value=0,
        max_value=50000000,
        value=50000000,
        step=100000
    )

    비급여잔여한도 = st.number_input(
        "비급여 연간 보장한도 잔액 (원)",
        min_value=0,
        max_value=50000000,
        value=50000000,
        step=100000
    )


st.divider()
st.header("7. 3대 비급여 특약 입력")

st.caption(
    "각 항목의 1회 의료비와 이번 치료 횟수를 입력하세요. "
    "이전까지 지급받은 보험금과 사용 횟수도 입력해야 잔여 한도를 계산할 수 있습니다."
)

# 도수치료 등
st.subheader("① 도수치료·체외충격파·증식치료")

therapy_cost = st.number_input(
    "해당 치료 1회당 비급여 의료비 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="therapy_cost"
)

therapy_visits = st.number_input(
    "이번 치료 횟수",
    min_value=0,
    value=0,
    step=1,
    key="therapy_visits"
)

therapy_previous_paid = st.number_input(
    "기존 연간 지급 보험금 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="therapy_paid"
)

therapy_previous_visits = st.number_input(
    "기존 연간 치료 횟수",
    min_value=0,
    value=0,
    step=1,
    key="therapy_previous"
)

therapy_improved = st.checkbox(
    "최초 10회 이후 추가 치료에 대해 증상 개선·병변 호전이 확인됨",
    value=False
)

st.divider()

# 비급여 주사료
st.subheader("② 비급여 주사료")

injection_cost = st.number_input(
    "주사치료 1회당 비급여 의료비 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="injection_cost"
)

injection_visits = st.number_input(
    "이번 주사치료 횟수",
    min_value=0,
    value=0,
    step=1,
    key="injection_visits"
)

injection_previous_paid = st.number_input(
    "기존 연간 지급 보험금 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="injection_paid"
)

injection_previous_visits = st.number_input(
    "기존 연간 주사치료 횟수",
    min_value=0,
    value=0,
    step=1,
    key="injection_previous"
)

st.caption(
    "항암제·항생제·희귀의약품을 위한 비급여 주사료는 "
    "이 특약이 아닌 일반 비급여 보상 대상일 수 있습니다."
)

st.divider()

# MRI/MRA
st.subheader("③ MRI·MRA")

mri_cost = st.number_input(
    "MRI·MRA 1회당 비급여 의료비 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="mri_cost"
)

mri_visits = st.number_input(
    "이번 MRI·MRA 검사 횟수",
    min_value=0,
    value=0,
    step=1,
    key="mri_visits"
)

mri_previous_paid = st.number_input(
    "기존 연간 지급 보험금 (원)",
    min_value=0,
    value=0,
    step=10000,
    key="mri_paid"
)

st.divider()
st.header("8. 예상 보험금 계산")

if st.button("보험금 계산하기", use_container_width=True):

    급여보험금 = 0
    비급여보험금 = 0
    details = []

    # 일반 급여·비급여 계산
    if calculation_visit_type == "통원":

        최소공제 = (
            10000
            if hospital_type == "의원급 의료기관·보건소 등"
            else 20000
        )

        급여공제 = max(
            최소공제,
            int(medical_cost * 0.20)
        )

        급여계산액 = max(
            0,
            medical_cost - 급여공제
        )

        급여보험금 = min(
            급여계산액,
            급여한도,
            급여잔여한도
        )

        비급여공제 = max(
            30000,
            int(non_covered_cost * 0.30)
        )

        비급여계산액 = max(
            0,
            non_covered_cost - 비급여공제
        )

        비급여보험금 = (
            min(비급여계산액, 비급여한도, 비급여잔여한도)
            if previous_visits < 100
            else 0
        )

        details.extend([
            f"급여 의료비: {medical_cost:,}원",
            f"급여 공제금액: {급여공제:,}원",
            f"급여 보상액: {급여보험금:,}원",
            f"일반 비급여 의료비: {non_covered_cost:,}원",
            f"일반 비급여 공제금액: {비급여공제:,}원",
            f"일반 비급여 보상액: {비급여보험금:,}원"
        ])

    else:

        기본급여보험금 = int(medical_cost * 0.80)
        현재본인부담금 = medical_cost * 0.20

        연간초과전 = max(0, previous_copay - 2000000)
        연간초과후 = max(
            0,
            previous_copay + 현재본인부담금 - 2000000
        )

        추가급여보험금 = int(연간초과후 - 연간초과전)

        급여계산액 = 기본급여보험금 + 추가급여보험금

        급여보험금 = min(
            급여계산액,
            급여잔여한도
        )

        일반비급여보험금 = int(non_covered_cost * 0.70)

        일평균병실료 = room_cost / hospital_days
        보상대상병실료 = min(
            일평균병실료,
            100000
        ) * hospital_days

        병실료보험금 = int(
            보상대상병실료 * 0.50
        )

        비급여계산액 = 일반비급여보험금 + 병실료보험금

        비급여보험금 = min(
            비급여계산액,
            비급여잔여한도
        )

        details.extend([
            f"급여 의료비: {medical_cost:,}원",
            f"급여 기본 보상액: {기본급여보험금:,}원",
            f"급여 추가 보상액: {추가급여보험금:,}원",
            f"급여 예상 보험금: {급여보험금:,}원",
            f"일반 비급여 의료비: {non_covered_cost:,}원",
            f"일반 비급여 보상액: {일반비급여보험금:,}원",
            f"상급병실료 보상액: {병실료보험금:,}원",
            f"일반 비급여 예상 보험금: {비급여보험금:,}원"
        ])

    # 3대 비급여 계산
    therapy_allowed = min(
        therapy_visits,
        max(0, 50 - therapy_previous_visits)
    )

    initial_remaining = max(
        0,
        10 - therapy_previous_visits
    )

    initial_current = min(
        therapy_allowed,
        initial_remaining
    )

    additional_current = therapy_allowed - initial_current

    if therapy_improved:
        therapy_eligible = initial_current + additional_current
    else:
        therapy_eligible = initial_current

    therapy_result = calculate_special(
        therapy_cost,
        therapy_eligible,
        therapy_previous_paid,
        3500000,
        therapy_previous_visits,
        50
    )

    injection_result = calculate_special(
        injection_cost,
        injection_visits,
        injection_previous_paid,
        2500000,
        injection_previous_visits,
        50
    )

    mri_result = calculate_special(
        mri_cost,
        mri_visits,
        mri_previous_paid,
        3000000,
        0,
        None
    )

    therapy_benefit = therapy_result["benefit"]
    injection_benefit = injection_result["benefit"]
    mri_benefit = mri_result["benefit"]

    special_total = (
        therapy_benefit
        + injection_benefit
        + mri_benefit
    )

    total_benefit = (
        급여보험금
        + 비급여보험금
        + special_total
    )

    # 결과 출력
    st.success("계산이 완료되었습니다.")

    st.subheader("예상 보험금")

    st.metric(
        "총 예상 보험금",
        f"{total_benefit:,}원"
    )

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "급여 예상 보험금",
            f"{급여보험금:,}원"
        )

    with col2:
        st.metric(
            "일반 비급여 예상 보험금",
            f"{비급여보험금:,}원"
        )

    st.metric(
        "3대 비급여 예상 보험금",
        f"{special_total:,}원"
    )

    st.divider()
    st.subheader("3대 비급여 계산 상세")

    st.write("**① 도수치료·체외충격파·증식치료**")
    st.write(f"- 1회당 의료비: {therapy_cost:,}원")
    st.write(f"- 1회당 공제금액: {therapy_result['deductible']:,}원")
    st.write(f"- 보상 가능한 이번 치료 횟수: {therapy_eligible}회")
    st.write(f"- 기존 사용 횟수: {therapy_previous_visits}회")
    st.write(f"- 예상 보험금: {therapy_benefit:,}원")

    st.write("**② 비급여 주사료**")
    st.write(f"- 1회당 의료비: {injection_cost:,}원")
    st.write(f"- 1회당 공제금액: {injection_result['deductible']:,}원")
    st.write(f"- 보상 적용 횟수: {injection_result['allowed_visits']}회")
    st.write(f"- 예상 보험금: {injection_benefit:,}원")

    st.write("**③ MRI·MRA**")
    st.write(f"- 1회당 의료비: {mri_cost:,}원")
    st.write(f"- 1회당 공제금액: {mri_result['deductible']:,}원")
    st.write(f"- 검사 횟수: {mri_visits}회")
    st.write(f"- 예상 보험금: {mri_benefit:,}원")

    st.divider()
    st.subheader("전체 계산 내역")

    for item in details:
        st.write(f"- {item}")

    st.divider()
    st.subheader("적용 기준")

    st.write(
        "3대 비급여는 각각 연간 한도를 별도로 적용합니다. "
        "도수치료·체외충격파·증식치료는 합산 연 350만원 및 50회, "
        "비급여 주사료는 연 250만원 및 50회, "
        "MRI·MRA는 연 300만원 한도입니다."
    )

    st.write(
        "3대 비급여의 1회당 공제금액은 "
        "3만원과 보장대상 의료비의 30% 중 큰 금액입니다."
    )

    st.write(
        "도수치료 등은 최초 10회 이후 증상 개선이나 "
        "병변 호전이 확인된 경우 추가 보상을 적용하도록 "
        "단순화했습니다."
    )

    st.caption(
        "본 계산기는 업로드된 2021년 약관을 기준으로 만든 "
        "포트폴리오용 단순화 모델입니다. 실제 지급 여부는 "
        "가입증권, 특약 가입 여부, 보상 제외 사유, 누적 지급액, "
        "치료 인정 기준 및 보험사 심사에 따라 달라질 수 있습니다."
    )


    st.divider()
    st.subheader("약관 근거 및 적용 페이지")

    st.caption(
        "아래 페이지는 업로드된 약관 PDF 뷰어 기준입니다. "
        "실제 계약의 가입증권·특약 및 개정 약관에 따라 달라질 수 있습니다."
    )

    if medical_cost > 0:
        with st.expander("급여 의료비 근거", expanded=True):
            st.write(
                "- 근거: 보통약관 제3조(보험금의 지급사유) 및 제5조(보험금의 지급한도)"
            )
            if calculation_visit_type == "통원":
                st.write(
                    "- 적용 내용: 급여 통원 의료비에서 의료기관 유형별 최소 공제금액과 "
                    "보장대상 의료비의 20% 중 큰 금액을 공제한 뒤, 1회 한도와 연간 잔여한도를 적용"
                )
            else:
                st.write(
                    "- 적용 내용: 급여 입원 의료비의 80%를 기본 보상하고, "
                    "연간 급여 본인부담금 200만원 초과분 관련 기준을 반영"
                )
            st.write("- PDF 위치: 11~12쪽(급여 보상 기준), 17쪽(급여 연간 한도)")

    if non_covered_cost > 0 or (calculation_visit_type == "입원" and room_cost > 0):
        with st.expander("일반 비급여 의료비 근거", expanded=True):
            st.write(
                "- 근거: 보통약관의 비급여 보상 관련 조항 및 지급한도 조항"
            )
            if calculation_visit_type == "통원":
                st.write(
                    "- 적용 내용: 3만원과 보장대상 의료비의 30% 중 큰 금액을 공제하고, "
                    "통원 1회 한도·연간 잔여한도·연 100회 제한을 적용"
                )
            else:
                st.write(
                    "- 적용 내용: 일반 비급여 입원 의료비의 70% 및 상급병실료 차액의 "
                    "50%(1일 평균 10만원 한도)를 기준으로 계산"
                )
            st.write("- PDF 위치: 39~40쪽")

    if therapy_cost > 0:
        with st.expander("도수치료·체외충격파·증식치료 근거", expanded=True):
            st.write(
                "- 근거: 3대 비급여 특별약관의 도수치료·체외충격파·증식치료 보상 규정"
            )
            st.write(
                "- 적용 내용: 1회당 3만원과 보장대상 의료비의 30% 중 큰 금액 공제, "
                "연간 350만원 및 합산 50회 한도"
            )
            st.write(
                "- 추가 조건: 최초 10회 이후에는 증상 개선 또는 병변 호전 확인 등 "
                "약관상 요건에 따라 추가 보상 여부 판단"
            )
            st.write("- PDF 위치: 43~44쪽")

    if injection_cost > 0:
        with st.expander("비급여 주사료 근거", expanded=True):
            st.write(
                "- 근거: 3대 비급여 특별약관의 비급여 주사료 보상 규정"
            )
            st.write(
                "- 적용 내용: 1회당 3만원과 보장대상 의료비의 30% 중 큰 금액 공제, "
                "연간 250만원 및 50회 한도"
            )
            st.write("- PDF 위치: 43~44쪽")

    if mri_cost > 0:
        with st.expander("MRI·MRA 근거", expanded=True):
            st.write(
                "- 근거: 3대 비급여 특별약관의 MRI·MRA 보상 규정"
            )
            st.write(
                "- 적용 내용: 1회당 3만원과 보장대상 의료비의 30% 중 큰 금액 공제, "
                "연간 300만원 한도"
            )
            st.write("- PDF 위치: 43~44쪽")
