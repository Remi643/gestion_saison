import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import random
from io import BytesIO

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(page_title="Gestion Saison", layout="wide")

# --- CONNEXION BASE DE DONNÉES ---
# On utilise une fonction pour maintenir la connexion sur le serveur
def get_connection():
    conn = sqlite3.connect("gestion_saison.db", check_same_thread=False)
    return conn

conn = get_connection()
cursor = conn.cursor()

# Initialisation des tables
cursor.execute("CREATE TABLE IF NOT EXISTS employes (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT, role TEXT, actif INTEGER DEFAULT 1)")
cursor.execute("CREATE TABLE IF NOT EXISTS producteurs (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT UNIQUE)")
cursor.execute("CREATE TABLE IF NOT EXISTS planning (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, producteur TEXT, encadreur TEXT, castreur1 TEXT, castreur2 TEXT, castreur3 TEXT, castreur4 TEXT)")
cursor.execute("CREATE TABLE IF NOT EXISTS pointage (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, employe TEXT, producteur TEXT, heures_debut TEXT, heures_fin TEXT, pause TEXT, total_decimal REAL)")
conn.commit()

# --- BARRE LATÉRALE (MENU) ---
st.sidebar.title("Menu Navigation")
page = st.sidebar.radio("Aller vers :", ["Tableau de Bord", "Planning du Jour", "Gestion Personnel", "Gestion Producteurs", "Statistiques & Exports"])

# --- 1. GESTION PERSONNEL ---
if page == "Gestion Personnel":
    st.header("👥 Gestion du personnel")
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Ajouter manuellement")
        nom = st.text_input("Nom Prénom")
        role = st.selectbox("Rôle", ["Castreur", "Encadreur"])
        if st.button("➕ Ajouter l'employé"):
            if nom:
                cursor.execute("INSERT INTO employes (nom, role) VALUES (?, ?)", (nom, role))
                conn.commit()
                st.success(f"{nom} ajouté !")
    
    with col2:
        st.subheader("Import Excel")
        file = st.file_uploader("Choisir un fichier Excel (colonnes 'nom' et 'role')", type=["xlsx"])
        if file and st.button("📥 Importer"):
            df = pd.read_excel(file)
            for _, row in df.iterrows():
                cursor.execute("INSERT INTO employes (nom, role) VALUES (?, ?)", (str(row['nom']), str(row['role'])))
            conn.commit()
            st.success("Importation réussie")

    st.divider()
    st.subheader("Liste des employés actifs")
    df_emp = pd.read_sql_query("SELECT id, nom, role FROM employes WHERE actif = 1 ORDER BY nom", conn)
    
    for idx, row in df_emp.iterrows():
        c1, c2, c3 = st.columns([3, 2, 1])
        c1.write(row['nom'])
        c2.write(f"({row['role']})")
        if c3.button("❌", key=f"del_emp_{row['id']}"):
            cursor.execute("UPDATE employes SET actif = 0 WHERE id = ?", (row['id'],))
            conn.commit()
            st.rerun()

# --- 2. GESTION PRODUCTEURS ---
elif page == "Gestion Producteurs":
    st.header("🚜 Gestion des Producteurs")
    
    new_p = st.text_input("Nom du nouveau producteur")
    if st.button("Ajouter Producteur"):
        try:
            cursor.execute("INSERT INTO producteurs (nom) VALUES (?)", (new_p,))
            conn.commit()
            st.success("Producteur ajouté")
        except:
            st.error("Existe déjà ou erreur")

    st.subheader("Liste des chantiers")
    df_prod = pd.read_sql_query("SELECT nom FROM producteurs ORDER BY nom", conn)
    st.table(df_prod)

# --- 3. PLANNING DU JOUR ---
elif page == "Planning du Jour":
    date_j = datetime.now().strftime("%d/%m/%Y")
    st.header(f"📅 Planning du {date_j}")

    # --- NOUVELLE ÉQUIPE ---
    with st.expander("➕ Créer une nouvelle équipe"):
        cursor.execute("SELECT nom FROM producteurs ORDER BY nom")
        prods = [r[0] for r in cursor.fetchall()]
        
        cursor.execute("SELECT nom FROM employes WHERE role = 'Encadreur' AND actif = 1")
        encs = [r[0] for r in cursor.fetchall()]
        
        cursor.execute("SELECT nom FROM employes WHERE role = 'Castreur' AND actif = 1")
        casts = [r[0] for r in cursor.fetchall()]

        p_sel = st.selectbox("Producteur", prods)
        e_sel = st.selectbox("Chef d'équipe", encs)
        
        col_c1, col_c2 = st.columns(2)
        c1 = col_c1.selectbox("Castreur 1", casts, key="c1")
        c2 = col_c1.selectbox("Castreur 2", casts, key="c2")
        c3 = col_c2.selectbox("Castreur 3", casts, key="c3")
        c4 = col_c2.selectbox("Castreur 4", casts, key="c4")

        if st.button("✅ Enregistrer l'équipe", type="primary"):
            cursor.execute("INSERT INTO planning (date, producteur, encadreur, castreur1, castreur2, castreur3, castreur4) VALUES (?,?,?,?,?,?,?)",
                           (date_j, p_sel, e_sel, c1, c2, c3, c4))
            conn.commit()
            st.rerun()

    st.divider()

    # --- AFFICHAGE ÉQUIPES ---
    cursor.execute("SELECT * FROM planning WHERE date = ?", (date_j,))
    teams = cursor.fetchall()

    for t in teams:
        with st.container(border=True):
            col_info, col_btn = st.columns([3, 1])
            with col_info:
                st.markdown(f"### 📍 {t[2]}")
                st.write(f"**Chef:** {t[3]} | **Équipe:** {t[4]}, {t[5]}, {t[6]}, {t[7]}")
            
            with col_btn:
                # Vérifier si pointé
                cursor.execute("SELECT id FROM pointage WHERE date = ? AND producteur = ? AND employe = ?", (date_j, t[2], t[3]))
                if cursor.fetchone():
                    st.success("✅ Pointé")
                else:
                    if st.button("⏱ Pointer Heures", key=f"btn_h_{t[0]}"):
                        st.session_state[f"show_form_{t[0]}"] = True

        # Formulaire de pointage (apparaît si on clique)
        if st.session_state.get(f"show_form_{t[0]}", False):
            with st.form(key=f"form_{t[0]}"):
                st.write(f"Pointage pour {t[2]}")
                h_deb = st.text_input("Début (HH:MM)", "08:00")
                h_fin = st.text_input("Fin (HH:MM)", "17:00")
                pause = st.number_input("Pause (min)", 60)
                
                if st.form_submit_button("Valider Pointage"):
                    try:
                        t1 = datetime.strptime(h_deb, "%H:%M")
                        t2 = datetime.strptime(h_fin, "%H:%M")
                        diff = (t2 - t1).total_seconds()/3600 - (pause/60)
                        
                        membres = [t[3], t[4], t[5], t[6], t[7]]
                        for m in membres:
                            cursor.execute("INSERT INTO pointage (date, employe, producteur, heures_debut, heures_fin, pause, total_decimal) VALUES (?,?,?,?,?,?,?)",
                                           (date_j, m, t[2], h_deb, h_fin, str(pause), round(diff, 2)))
                        conn.commit()
                        st.session_state[f"show_form_{t[0]}"] = False
                        st.rerun()
                    except:
                        st.error("Format d'heure invalide")

# --- 4. STATISTIQUES & EXPORTS ---
elif page == "Statistiques & Exports":
    st.header("📊 Contrôle et Exports")
    
    df_stats = pd.read_sql_query("SELECT * FROM pointage ORDER BY id DESC", conn)
    
    # Filtres
    list_p = ["TOUS"] + list(df_stats['producteur'].unique())
    f_prod = st.selectbox("Filtrer par producteur", list_p)
    
    if f_prod != "TOUS":
        df_stats = df_stats[df_stats['producteur'] == f_prod]
    
    st.dataframe(df_stats, use_container_width=True)

    # Export Excel
    if not df_stats.empty:
        output = BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df_stats.to_excel(writer, index=False, sheet_name='Pointages')
        
        st.download_button(
            label="📥 Télécharger en Excel",
            data=output.getvalue(),
            file_name=f"export_heures_{datetime.now().strftime('%d_%m')}.xlsx",
            mime="application/vnd.ms-excel"
        )

# --- TABLEAU DE BORD (ACCUEIL) ---
else:
    st.title("🌱 Bienvenue sur l'App de Saison")
    col1, col2, col3 = st.columns(3)
    
    cursor.execute("SELECT COUNT(*) FROM employes WHERE actif=1")
    col1.metric("Employés actifs", cursor.fetchone()[0])
    
    cursor.execute("SELECT COUNT(DISTINCT producteur) FROM planning WHERE date = ?", (datetime.now().strftime("%d/%m/%Y"),))
    col2.metric("Chantiers aujourd'hui", cursor.fetchone()[0])
    
    cursor.execute("SELECT SUM(total_decimal) FROM pointage WHERE date = ?", (datetime.now().strftime("%d/%m/%Y"),))
    total_h = cursor.fetchone()[0] or 0
    col3.metric("Heures cumulées (J)", f"{total_h}h")

    st.info("Utilisez le menu à gauche pour naviguer entre les sections.")