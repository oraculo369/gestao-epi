import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

# Configuração da página para o Gerente
st.set_page_config(page_title="Módulo - EPIs", layout="wide")


def conectar_banco():
    conn = sqlite3.connect("producao.db")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


st.markdown("# 📊 Painel Administrativo — Gestão Geral")

menu_admin = st.segmented_control(
    "Módulos Administrativos:",
    options=["🛡️ Gestão de EPIs"],
    default="🛡️ Gestão de EPIs"
)
st.markdown("---")

if menu_admin == "🛡️ Gestão de EPIs":
    st.subheader("Controle de Entrega e Ficha de EPIs")

    aba_home, aba_cadastrar, aba_historico, aba_operadores = st.tabs([
        "🏠 Indicadores e Gráficos",
        "📋 Registrar Nova Entrega",
        "🔍 Consultar Ficha de EPI por Operador",
        "👥 Cadastrar/Editar Operadores"
    ])

    # --- BUSCA DE DADOS COM CENTRO DE CUSTO DO OPERADOR ---
    conn = conectar_banco()
    query_completa = """
        SELECT 
            c.id_entrega AS [ID],
            c.id_operador AS [Cód. Op],
            COALESCE(o.nome, 'OPERADOR NÃO ENCONTRADO') AS [Nome Operador],
            COALESCE(o.centro_custo, 'NÃO DEFINIDO') AS [Centro de Custo / Setor],
            c.tipo_epi AS [EPI],
            c.ca_numero AS [C.A.],
            c.data_entrega AS [Data Entrega],
            c.status AS [Status],
            c.observacao AS [Notas/Validações]
        FROM controle_epis c
        LEFT JOIN operadores o ON UPPER(c.id_operador) = UPPER(o.id_operador)
        ORDER BY c.id_entrega DESC
    """
    df_geral = pd.read_sql_query(query_completa, conn)
    df_operadores_bd = pd.read_sql_query(
        """
        SELECT 
            id_operador AS [Código], 
            nome AS [Nome do Operador], 
            COALESCE(centro_custo, 'NÃO DEFINIDO') AS [Centro de Custo] 
        FROM operadores 
        ORDER BY id_operador
        """,
        conn
    )
    conn.close()

    # =====================================================================
    # ABA 1: HOME (INDICADORES E GRÁFICOS)
    # =====================================================================
    with aba_home:
        st.write("### 📈 Painel Visual e Filtros Analíticos de EPIs")

        if st.button("🔄 Atualizar Dados", key="btn_refresh_home"):
            st.rerun()

        # Cartões de Resumo (KPIs)
        total_entregues = len(df_geral[df_geral["Status"] == "Entregue"]) if not df_geral.empty else 0
        total_solicitados = len(df_geral[df_geral["Status"] == "Solicitado"]) if not df_geral.empty else 0
        total_operadores = len(df_operadores_bd)

        kpi1, kpi2, kpi3 = st.columns(3)
        with kpi1:
            st.metric(label="✅ Total de EPIs Entregues", value=total_entregues)
        with kpi2:
            st.metric(label="⏳ Aguardando Entrega (Solicitados)", value=total_solicitados)
        with kpi3:
            st.metric(label="👷 Operadores Cadastrados", value=total_operadores)

        st.markdown("---")

        if df_geral.empty:
            st.info("Nenhum registro de EPI encontrado no banco de dados para gerar gráficos.")
        else:
            with st.expander("🔍 Filtrar Painel por Status ou Centro de Custo / Setor", expanded=True):
                c1, c2 = st.columns(2)
                with c1:
                    lista_status = ["TODOS"] + sorted(list(df_geral["Status"].unique()))
                    status_sel = st.selectbox("Selecione o Status da Entrega:", lista_status, key="status_home")
                with c2:
                    lista_setores_home = ["TODOS"] + sorted(list(df_geral["Centro de Custo / Setor"].unique()))
                    setor_sel = st.selectbox("Filtrar por Centro de Custo / Setor:", lista_setores_home, key="setor_home")

            df_filtrado_home = df_geral.copy()
            if status_sel != "TODOS":
                df_filtrado_home = df_filtrado_home[df_filtrado_home["Status"] == status_sel]
            if setor_sel != "TODOS":
                df_filtrado_home = df_filtrado_home[df_filtrado_home["Centro de Custo / Setor"] == setor_sel]

            col_grafico1, col_grafico2 = st.columns(2)

            with col_grafico1:
                st.write("**📦 Distribuição por Tipo de EPI (Volumetria)**")
                contagem_epis = df_filtrado_home["EPI"].value_counts()
                st.bar_chart(contagem_epis, horizontal=True, color="#3B82F6")

            with col_grafico2:
                st.write("**🏭 Consumo de EPIs por Centro de Custo / Setor**")
                contagem_setores = df_filtrado_home["Centro de Custo / Setor"].value_counts()
                st.bar_chart(contagem_setores, horizontal=True, color="#EF4444")

            st.markdown("---")
            st.write("### 🧮 Matriz Cruzada: Quantidade de EPIs por Centro de Custo / Setor")

            if df_filtrado_home.empty:
                st.warning("Nenhum dado corresponde aos filtros selecionados acima.")
            else:
                matriz_cruzada = df_filtrado_home.pivot_table(
                    index="EPI",
                    columns="Centro de Custo / Setor",
                    values="ID",
                    aggfunc="count",
                    fill_value=0
                )
                st.dataframe(matriz_cruzada, width="stretch")

    # =====================================================================
    # ABA 2: REGISTRAR NOVA ENTREGA
    # =====================================================================
    with aba_cadastrar:
        if df_operadores_bd.empty:
            st.warning("⚠️ Nenhum operador cadastrado. Cadastre um operador na aba 'Cadastrar/Editar Operadores' antes de registrar entregas.")
        else:
            opcoes_operadores = {
                f"{row['Código']} - {row['Nome do Operador']} ({row['Centro de Custo']})": row["Código"]
                for _, row in df_operadores_bd.iterrows()
            }

            with st.form("form_entrega_epi", clear_on_submit=True):
                st.write("### Lançamento de Entrega de Equipamento")
                col1, col2 = st.columns(2)
                with col1:
                    operador_selecionado = st.selectbox(
                        "Operador Beneficiário",
                        options=list(opcoes_operadores.keys())
                    )
                    tipo_epi = st.selectbox(
                        "Selecione o EPI entregue",
                        [
                            "Óculos de Proteção",
                            "Luva de Raspa/Vaqueta",
                            "Bota de Segurança com Biqueira",
                            "Protetor Auricular (Plug/Abafador)",
                            "Máscara de Solda",
                            "Avental de Raspa",
                            "Capacete de Segurança"
                        ]
                    )
                with col2:
                    ca_numero = st.text_input("Número do C.A. (Opcional - Apenas Números)")
                    data_entrega = st.date_input("Data de Entrega do Equipamento", value=datetime.now().date())

                obs_epi = st.text_area("Observações Adicionais (Ex: Substituição por desgaste)")

                st.markdown("---")
                declarar_obrigatorio = st.checkbox(
                    "⚠️ Confirmo e declaro que o uso deste equipamento selecionado é obrigatório e indispensável para o operador.",
                    value=False
                )

                btn_salvar_epi = st.form_submit_button("Confirmar e Salvar Entrega")

            if btn_salvar_epi:
                ca_limpo = ca_numero.strip()

                if not declarar_obrigatorio:
                    st.error(f"❌ Ação Bloqueada: Você precisa confirmar que o uso de '{tipo_epi}' é OBRIGATÓRIO para registrar a entrega!")
                elif ca_limpo and not ca_limpo.isdigit():
                    st.error("❌ Erro de Validação: O número do C.A. deve conter apenas números (ex: 12345) ou ficar em branco.")
                else:
                    id_operador_epi = opcoes_operadores[operador_selecionado]
                    obs_final = f"[{tipo_epi.upper()} OBRIGATÓRIO CONFIRMADO] {obs_epi}".strip()
                    ca_final = ca_limpo if ca_limpo else "Não Informado"

                    conn = conectar_banco()
                    cursor = conn.cursor()
                    cursor.execute(
                        """
                        INSERT INTO controle_epis (id_operador, tipo_epi, ca_numero, data_entrega, status, observacao)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (id_operador_epi, tipo_epi, ca_final, str(data_entrega), "Solicitado", obs_final)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"📦 Entrega de '{tipo_epi}' para {operador_selecionado} registrada com sucesso!")
                    st.rerun()

    # =====================================================================
    # ABA 3: CONSULTAR FICHA DE EPIS
    # =====================================================================
    with aba_historico:
        st.write("### Histórico e Edição de Fichas de Cautela")
        st.caption("💡 Dica: Dê dois cliques na coluna 'Status' para alterá-lo. O sistema salvará na hora!")

        if df_geral.empty:
            st.info("Nenhuma entrega de EPI cadastrada no sistema.")
        else:
            df_exibicao_limpa = df_geral[[
                "ID", "Cód. Op", "Nome Operador", "Centro de Custo / Setor", "EPI", "C.A.", "Data Entrega", "Status", "Notas/Validações"
            ]].copy()

            f1, f2 = st.columns(2)
            with f1:
                lista_ops = ["TODOS"] + sorted(list(df_exibicao_limpa["Cód. Op"].unique()))
                filtro_op_epi = st.selectbox("Filtrar ficha técnica por Operador:", lista_ops, key="filtro_op_consulta")
            with f2:
                lista_cc_ficha = ["TODOS"] + sorted(
                    list(df_exibicao_limpa["Centro de Custo / Setor"].unique())
                )
                filtro_cc_epi = st.selectbox(
                    "Filtrar por Centro de Custo / Setor:",
                    lista_cc_ficha,
                    key="filtro_cc_consulta"
                )

            if filtro_op_epi != "TODOS":
                df_exibicao_limpa = df_exibicao_limpa[
                    df_exibicao_limpa["Cód. Op"] == filtro_op_epi
                ]
            if filtro_cc_epi != "TODOS":
                df_exibicao_limpa = df_exibicao_limpa[
                    df_exibicao_limpa["Centro de Custo / Setor"] == filtro_cc_epi
                ]

            df_exibicao_limpa = df_exibicao_limpa.reset_index(drop=True)
            df_editado = st.data_editor(
                df_exibicao_limpa,
                width="stretch",
                hide_index=True,
                disabled=[
                    "ID",
                    "Cód. Op",
                    "Nome Operador",
                    "Centro de Custo / Setor",
                    "EPI",
                    "C.A.",
                    "Data Entrega",
                    "Notas/Validações"
                ],
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status",
                        options=["Solicitado", "Entregue", "Reprovado", "Substituído"],
                        required=True,
                    )
                },
                key="editor_fichas"
            )

            alteracoes = df_editado[
                df_editado["Status"] != df_exibicao_limpa["Status"]
            ]
            if not alteracoes.empty:
                conn = conectar_banco()
                cursor = conn.cursor()
                for _, row in alteracoes.iterrows():
                    cursor.execute(
                        "UPDATE controle_epis SET status = ? WHERE id_entrega = ?",
                        (row["Status"], int(row["ID"]))
                    )
                conn.commit()
                conn.close()
                st.success("Alterações de status salvas com sucesso!")
                st.rerun()

            # Exportação NR-06
            st.markdown("---")
            st.write("#### 📄 Exportar Ficha de Cautela para Auditoria / Assinatura (NR-06)")
            df_exportacao = df_editado.copy()
            df_exportacao["Assinatura / Visto do Operador"] = "____________________________"
            csv_bytes = df_exportacao.to_csv(index=False, sep=";").encode("utf-8-sig")
            nome_arquivo = (
                f"ficha_epi_{filtro_op_epi}_{datetime.now().strftime('%Y%m%d')}.csv"
            )
            st.download_button(
                label="📥 Baixar Ficha de EPI (Abrir no Excel)",
                data=csv_bytes,
                file_name=nome_arquivo,
                mime="text/csv"
            )

    # =====================================================================
    # ABA 4: CADASTRAR/EDITAR OPERADORES
    # =====================================================================
    with aba_operadores:
        st.write("### 👥 Gestão de Operadores e Centros de Custo")

        setores_padrao = [
            "SOLDAGEM",
            "MONTAGEM GERAL",
            "PINTURA",
            "USINAGEM",
            "ALMOXARIFADO",
            "MANUTENÇÃO",
            "EXPEDIÇÃO"
        ]
        setores_banco = (
            list(df_operadores_bd["Centro de Custo"].unique())
            if not df_operadores_bd.empty
            else []
        )
        lista_centros_custo = sorted(list(set(setores_padrao + setores_banco)))

        with st.form("form_novo_operador", clear_on_submit=True):
            st.write("Adicionar Novo Operador")
            c1, c2, c3 = st.columns([1, 2, 1.5])
            with c1:
                novo_id = st.text_input("Código (Ex: OP04)").upper().strip()
            with c2:
                novo_nome = st.text_input("Nome Completo").upper().strip()
            with c3:
                cc_selecionado = st.selectbox(
                    "Centro de Custo / Setor",
                    options=lista_centros_custo + ["+ OUTRO (DIGITAR ABAIXO)"]
                )
            cc_customizado = st.text_input(
                "Caso tenha escolhido '+ OUTRO', digite o nome do novo Centro de Custo:"
            ).upper().strip()
            btn_salvar_op = st.form_submit_button("Cadastrar Operador")

        if btn_salvar_op:
            cc_final = (
                cc_customizado
                if cc_selecionado == "+ OUTRO (DIGITAR ABAIXO)"
                else cc_selecionado
            )
            if not novo_id or not novo_nome:
                st.error("❌ Os campos Código e Nome Completo são obrigatórios!")
            elif not cc_final:
                st.error("❌ Digite o nome do novo Centro de Custo ou selecione um da lista!")
            else:
                conn = conectar_banco()
                cursor = conn.cursor()
                try:
                    cursor.execute(
                        """
                        INSERT INTO operadores (id_operador, nome, centro_custo)
                        VALUES (?, ?, ?)
                        """,
                        (novo_id, novo_nome, cc_final)
                    )
                    conn.commit()
                    st.success(
                        f"✅ Operador {novo_nome} ({novo_id}) vinculado ao setor "
                        f"'{cc_final}' com sucesso!"
                    )
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error(
                        f"❌ Erro: O código '{novo_id}' já está em uso por outro operador."
                    )
                finally:
                    conn.close()

        st.markdown("---")
        st.write("### 📝 Editar Operadores e Transferir Setor / Centro de Custo")
        st.caption(
            "💡 Dica: Dê dois cliques no 'Nome do Operador' ou no 'Centro de Custo' "
            "para atualizar. O dashboard será recalculado automaticamente."
        )

        if df_operadores_bd.empty:
            st.info("Nenhum operador cadastrado.")
        else:
            df_ops_base = df_operadores_bd.reset_index(drop=True)
            df_ops_editado = st.data_editor(
                df_ops_base,
                width="stretch",
                hide_index=True,
                disabled=["Código"],
                column_config={
                    "Centro de Custo": st.column_config.SelectboxColumn(
                        "Centro de Custo",
                        options=lista_centros_custo,
                        required=True,
                    )
                },
                key="editor_operadores"
            )

            alteracoes_op = df_ops_editado[
                (df_ops_editado["Nome do Operador"] != df_ops_base["Nome do Operador"])
                | (df_ops_editado["Centro de Custo"] != df_ops_base["Centro de Custo"])
            ]
            if not alteracoes_op.empty:
                conn = conectar_banco()
                cursor = conn.cursor()
                try:
                    for _, row in alteracoes_op.iterrows():
                        novo_nome_limpo = str(row["Nome do Operador"]).upper().strip()
                        novo_cc_limpo = str(row["Centro de Custo"]).upper().strip()
                        if novo_nome_limpo and novo_cc_limpo:
                            cursor.execute(
                                """
                                UPDATE operadores
                                SET nome = ?, centro_custo = ?
                                WHERE id_operador = ?
                                """,
                                (novo_nome_limpo, novo_cc_limpo, row["Código"])
                            )
                    conn.commit()
                    st.success("Dados do operador atualizados com sucesso!")
                    st.rerun()
                finally:
                    conn.close()
