
import streamlit as st


# Mock chatbot backend - temporary for development
def mock_handle_turn(session_id, user_query):
    return {
        "answer": "This is a simulated HR policy answer.",
        "citations": [
            {
                "doc_name": "Sample Leave Policy",
                "section_id": "1.1",
                "section_title": "Annual Leave"
            }
        ],
        "grounded": True,
        "standalone_query": user_query,
        "retrieved_chunks": []
    }


# Streamlit page configuration
st.set_page_config(
    page_title="HR Policy Guide",
    page_icon="💬"
)

st.title("Employee HR Policy Guide")

st.caption("BITS Pilani | Group 75 | P14")

st.info("Development Mode: Mock chatbot backend is active.")


# User input
question = st.text_input("Enter your HR question")


# Submit button
if st.button("Submit"):

    if not question.strip():
        st.warning("Please enter a valid question.")

    else:
        response = mock_handle_turn("session-001", question)

        st.success("Question processed successfully.")

        st.subheader("Your Question")
        st.write(question)

        st.subheader("HR Policy Answer")
        st.write(response["answer"])

        st.subheader("Policy Citations")

        for citation in response["citations"]:
            st.write(
                f'{citation["doc_name"]} | '
                f'Section {citation["section_id"]} | '
                f'{citation["section_title"]}'
            )

        st.caption("Simulated response - not verified HR policy information.")

        with st.expander("View Debug Information"):
            st.json(response)
