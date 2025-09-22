import streamlit as st 
import pandas as pd
import numpy as np
from openai import AzureOpenAI
from docx import Document
import os
from streamlit_option_menu import option_menu # for sidebar
from numpy.linalg import norm
import re

st.set_page_config(layout="wide")
st.markdown(
        """
        <style>
        [title="Show password text"] {display: none;}
        </style>
        """,
        unsafe_allow_html=True,
        )


def main():	
    
    with st.sidebar:
        
        a,b,c=st.columns([1,1,1]) # creates 3 columns of same size
        api_key=st.text_input(":red[2. Insert the Key]", type="password", autocomplete="current-password")
        emb_key=st.text_input(":red[3. Insert the Key (for vectorization)]", type="password", autocomplete="current-password")
        topic = option_menu(None,["Simple analysis","Cleaning","Vectorize","Question","Rewrite report"],menu_icon="app-indicator", default_index=0)
         
    # --- Configuration ---
    endpoint = "https://gts-firstmodel.openai.azure.com/"
    deployment = "gpt-4.1"  # your GPT-4.1 deployment name
    subscription_key = api_key
    api_version = "2024-12-01-preview"
    
    client = AzureOpenAI(
        api_key=subscription_key,
        azure_endpoint=endpoint,
        api_version=api_version)
    
    # Nom du déploiement d’embeddings (à créer dans ton portail Azure)
    EMBEDDING_MODEL = "text-embedding-ada-002"
    
    def clean_docx_remove_labels(file, output_path):
        doc = Document(file)
        new_doc = Document()

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue  # ignorer lignes vides
            text = re.sub(r"\(?P\d+\)?", "", text, flags=re.I)
            text = re.sub(r"^enqu[eêé]teur[s]?\s*\d*+\s*[:\-]?\s*(et\s*\d+)?", "", text, flags=re.I)
            text = re.sub(r"^enqu[eêé]trice[s]?\s*\d*+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^(?:[Ll][’']?\s*)?(?:enqu[eéê]t[eé]e?s?)\s*\d*\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^r[ée][p]?ondant[e]?[s]?\s*\d*+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^chercheur[es]?\s*\d*+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^participant[es]?\s*\d*+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^p\.?\s*\d+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^questions?\s*(?:p\.?\s*\d+|\d+)?+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^r[eé]ponses?\s*(?:p\.?\s*\d+|\d+)?+\s*[:\-]?\s*", "", text, flags=re.I)
            text = re.sub(r"^\d*(?:p\.?\s*\d+|\d+)?+\s*[:,\-]?\s*", "", text, flags=re.I)
                # Nettoyage espaces multiples
            text = re.sub(r"\s+", " ", text).strip()

            
            # Normalisation : mettre une majuscule au début si la ligne n'est pas vide
            if text:
                text = text[0].upper() + text[1:]

            if text:
                new_doc.add_paragraph(text)

        new_doc.save(output_path)
    
    
    # --- Similarité cosinus ---
    def cosine_similarity(a, b):
        a = np.array(a, dtype=np.float32)
        b = np.array(b, dtype=np.float32)

        return np.dot(a, b) / (norm(a) * norm(b))

    # --- Chercher les top-k chunks ---
    def search_chunks(query, data, k=3):
        # Obtenir embedding de la question
        # # ta fonction Azure

        # Calculer similarité cosinus pour chaque chunk
        sims = []
        for i, row in data.iterrows():
            sim = cosine_similarity(query, row["embedding"])
            sims.append((i, sim))

        # Trier par similarité décroissante
        sims = sorted(sims, key=lambda x: x[1], reverse=True)

        # Retourner les k meilleurs
        top_idx = [idx for idx, sim in sims[:k]]
        return data.iloc[top_idx]

    def get_embedding(text, model=EMBEDDING_MODEL):
        response = client.embeddings.create(
                model=model,
                input=text
            )
        return response.data[0].embedding

    def search(query, k=5):
        q_emb = np.array(get_embedding(query)).astype("float32").reshape(1, -1)
        D, I = index.search(q_emb, k)  # distances + indices
        results = data.iloc[I[0]]
        return results

    def extract_text_from_docx(file):
        doc = Document(file)
        text_content = []

        # Paragraphes
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                if text.endswith("?"):
                    text_content.append("\n")
                text_content.append(text)

        # Tableaux
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        text_content.append(cell.text)

        return "\n".join(text_content)


    
    if topic=="Simple analysis":
        
        # Upload de fichiers DOCX
        uploaded_files = st.file_uploader(
        "Déposez vos fichiers DOCX ici",
        type=["docx"],            
        accept_multiple_files=True
        )
        
        data=pd.DataFrame(columns=["file","Sécurité","Économie","Déplacement","Groupes vulnérables",
                               "Préoccupations","Priorités","Cohésion_sociale_positives","Cohésion_sociale_negatives",
                                "Entraide_gestion_conflit_bonne_pratiques","Entraide_gestion_conflit_a_ameliorer",
                                "Entraide_gestion_conflit_suggestions_humactor","Perception_aid_positive",
                               "Perception_aid_negative","Perception_aid_crm"])
        
        if st.button("Go"):
            
            
                        
            for uploaded_file in uploaded_files:
                st.write("Treating "+uploaded_file.name)
                text = extract_text_from_docx(uploaded_file)
            
                line=[]
                for question in ["Quel est le contexte et situation dans les communautés du point de vue de la sécurité?",
                                 "Quel est le contexte et situation dans les communautés du point de vue de l'économie'?",
                                 "Quel est le contexte et situation dans les communautés du point de vue des déplacements de population?",
                                 "Qui sont les groupes les plus vulnérables dans les communautés?",
                        "Quelles sont les principales préocuppations des communautés?",
                        "Quelles sont les principales priorités des communautés?",
                        "Quels sont les points positifs du point de vue de la cohésion sociale?",
                        "Quels sont les points négatifs du point de vue de la cohésion sociale?",
                        "Quelles sont les bonnes pratiques en terme de mécanismes d'entraide et de gestion des conflits?",
                        "Qu'est ce qui doit être amélioré en terme de mécanismes d'entraide et de gestion des conflits?",
                        "Quelles sont les suggestions pour les acteurs humanitaires pour améliorer les mécanismes d'entraide et de gestion des conflits?",
                        "Quelles sont les perceptions positives au sujet de l'aide humanitaire?",
                        "Quelles sont les perceptions négatives au sujet de l'aide humanitaire?",
                        "Quelles sont les perceptions au sujet des mécanismes de redevabilité et de gestion des feedback par les humanitaires"]:
                    st.write(question)
                    response = client.chat.completions.create(
                        model=deployment,
                        messages=[
                        {
                        "role": "system",
                        "content": (
                            "You are an information extractor. "
                            "You will extract from the given text the answer to a specific question. "
                            "You will summarize the answer of the given question in maximum 50 words"
                            "If the text does not contain the answer, respond with: NONE. "
                            "Question: " + question
                        ),
                        },
                        {
                        "role": "user",
                        "content": text  # <<<<<< ton texte va ici
                        }
                        ],
                        max_completion_tokens=150,
                        temperature=0
                        )
                    extracted = response.choices[0].message.content.strip()
                    line.append(extracted)
                
                data.loc[len(data)]=[uploaded_file.name]+line
                data.to_csv("drc_table.csv")
    
            st.write(data)
        
    elif topic=="Vectorize":
        # Upload de fichiers DOCX
        uploaded_files = st.file_uploader(
        "Déposez vos fichiers DOCX ici",
        type=["docx"],
        accept_multiple_files=True
        )
        
        data=pd.DataFrame(columns=["ID","Where","Type","Who","Who_KII","Chunk"])
        
        for uploaded_file in uploaded_files:
            st.write("Processing : "+uploaded_file.name)
            meta=uploaded_file.name.split("_")
            if meta[2]=="KII":
                meta=meta[:5]
            else:
                meta=meta[:4]+[""]
            text = extract_text_from_docx(uploaded_file)
            L=text.split("\n\n")
            
            chunks = []
            current = []
            current_len = 0

            for para in L:
                words = para.split()
                para_len = len(words)

                if current_len + para_len < 200: 
                    current.extend(words)
                    current_len += para_len

                elif current_len + para_len <= 500:
                    current.extend(words)
                    chunks.append(" ".join(current))
                    current = []
                    current_len =0   
                else: 
                    current.extend(words)
                    text = " ".join(current)

                    sentences = re.split(r'(?<=[.?!])\s*', text)
                    buffer = []
                    buf_len = 0
                    
                    remaining_len=len(text.split())

                    for sent in sentences:
                        s_words = sent.split()
                        s_len = len(s_words)
                        remaining_len = remaining_len - s_len

                        if buf_len + s_len < 200:
                            buffer.extend(s_words)
                            buf_len += s_len                        
                        else:
                            buffer.extend(s_words)
                            chunks.append(" ".join(buffer))
                            current=[]
                            current_len=0
                            buffer = []
                            buf_len = 0                        
                            if 200 <=remaining_len <500:
                                # calcule ce qui reste
                                remaining=[]
                                for w in sentences[sentences.index(sent)+1:]:
                                    remaining.extend(w.split())
                                chunks.append(" ".join(remaining))
                                break
                            
                        current = buffer
                        current_len = buf_len
                            
            # Add the last chunk
            if len(current)>0 :
                if len(current)>100:
                    chunks.append(" ".join(current))
                else:
                    chunks[-1]+=" ".join(current)

                
            for k in chunks:
                data.loc[len(data)]=meta+[k]
                
        data["wordcount"]=data["Chunk"].apply(lambda x: len(x.split()))
        st.write(data)
        
        if st.button("Save to pickle"):
            client = AzureOpenAI(
                api_key=emb_key,
                api_version="2023-12-01-preview",
                azure_endpoint="https://gts-firstmodel.openai.azure.com/"
            )
            data["embedding"] = data["Chunk"].apply(lambda x: get_embedding(x))
            
            data.to_pickle("drc.pkl")

    elif topic=="Question":
        
        project=st.selectbox("Select project",[i for i in os.listdir(".") if i.endswith(".pkl")])
        data=pd.read_pickle(project)
        question=st.text_input("Ask your question")
        query = get_embedding(question)
        results=pd.DataFrame()
        
        st.write(data)

        if st.button("Go"):
            results=pd.DataFrame()
            for i in data["ID"].unique():
                df = search_chunks(query, data[data["ID"]==i].reset_index(drop=True), k=2)
                results=pd.concat([results,df])
            
            # rajouter un filtre par FGD/KII

            def format_with_meta(df):
                lines = []
                for i, row in enumerate(df.itertuples(index=False), start=1):
                    header = (
                        f"[ID: {row.ID} | Type: {row.Type} | "
                        f"Where: {row.Where} | Who: {row.Who}]"
                    )
                    chunk = str(row.Chunk).strip()
                    lines.append(header + "\n" + chunk)
                return "\n\n---\n\n".join(lines)

            context = format_with_meta(results)

       
            response = client.chat.completions.create(
                model=deployment,
                messages=[
                        {
                        "role": "system",
                        "content": (
                            "Tu es un rédacteur de rapports humanitaires."
                            "En te basant uniquement sur les extraits suivants, rédige une réponse claire et structurée."
                            "Indique la source (Village, Gender, Type, Vulnerables) quand c’est pertinent."
                            "Donne une citation pour illustrer cela."
                            "Ecris une reponse en maximum 500 mots"
                            "Question: " + question
                        ),
                        },
                        {
                        "role": "user",
                        "content": context  # <<<<<< ton texte va ici
                        }
                        ],
                max_completion_tokens=1500
            )

            st.write(response.choices[0].message.content)
    elif topic== "Rewrite report":
        style=st.text_input("put the style here")
        report=st.text_input("put the part to rewrite here")
        if st.button("Go"):
            
            response = client.chat.completions.create(
                    model=deployment,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Tu es un rédacteur de rapports humanitaires. "
                                "Réécris le texte fourni par l’utilisateur dans un style clair, professionnel et adapté à un rapport interne. "
                                "Respecte la terminologie humanitaire et conserve les informations factuelles. "
                                "Utilise le style du rapport de référence si fourni."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                "Rapport de référence (style à imiter) :\n" + style + "\n\n"
                                "Texte à réécrire :\n" + report
                            ),
                        },
                    ],
                    max_completion_tokens=2000
                )
            st.write(response.choices[0].message.content)

        

    
    else:
        uploaded_files = st.file_uploader(
        "Déposez vos fichiers DOCX ici",
        type=["docx"],
        accept_multiple_files=True
        )

        for uploaded_file in uploaded_files:
            clean_docx_remove_labels(uploaded_file,uploaded_file.name.replace(".docx", "_clean.docx"))
                

if __name__ == '__main__':
    main()

    
