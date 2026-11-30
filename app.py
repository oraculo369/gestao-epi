import streamlit as st
import psycopg2
from psycopg2 import IntegrityError
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Módulo - EPIs", layout="wide")


# =====================================================================
# CONTROLE DE AUTENTICAÇÃO (LOGIN)
# =====================================================================
def verificar_login():
    if "autenticado" not in st.session_state:
        st.session_state["autenticado"] = False

    if not st.session_state["autenticado"]:
        col_esq, col_centro, col_dir = st.columns([1, 1.5, 1])
        with col_centro:
            st.markdown("## 🔒 Acesso Restrito — Gestão de EPIs")
            st.caption("Insira a senha administrativa para acessar o painel.")
            with st.form("form_login"):
                senha_digitada = st.text_input(
                    "Senha de Acesso", type="password")
                btn_entrar = st.form_submit_button(
                    "Entrar", use_container_width=True)

            if btn_entrar:
                senha_correta = st.secrets.get("APP_PASSWORD", "")
                if senha_correta and senha_digitada == senha_correta:
                    st.session_state["autenticado"] = True
                    st.rerun()
                else:
                    st.error("❌ Senha incorreta. Tente novamente.")
        st.stop()


verificar_login()


# =====================================================================
# FUNÇÕES DE BANCO DE DADOS
# =====================================================================
def conectar_banco():
    db_url = st.secrets.get("DATABASE_URL", "").strip()
    if not db_url:
        raise ValueError(
            "A variável DATABASE_URL não foi encontrada nos Secrets.")
    return psycopg2.connect(db_url, sslmode="require")


def carregar_dataframe(query, conn):
    with conn.cursor() as cur:
        cur.execute(query)
        dados = cur.fetchall()
        colunas = [desc[0] for desc in cur.description]
    return pd.DataFrame(dados, columns=colunas)


def validar_codigo_erp(codigo):
    return len(codigo) == 8 and codigo.isdigit()


# =====================================================================
# CABEÇALHO E BOTÃO DE SAIR
# =====================================================================
col_titulo, col_sair = st.columns([6, 1])
with col_titulo:
    st.markdown("# 📊 Painel Administrativo — Gestão Geral")
with col_sair:
    st.write("")
    if st.button("🚪 Sair", use_container_width=True):
        st.session_state["autenticado"] = False
        st.rerun()

menu_admin = st.segmented_control(
    "Módulos Administrativos:",
    options=["🛡️ Gestão de EPIs"],
    default="🛡️ Gestão de EPIs"
)
st.markdown("---")

if menu_admin == "🛡️ Gestão de EPIs":
    st.subheader("Controle de Entrega e Registro de EPIs")

    aba_home, aba_cadastrar, aba_historico, aba_operadores, aba_produtos = st.tabs([
        "🏠 Indicadores e Gráficos",
        "📋 Registrar Nova Entrega",
        "🔍 Consultar Registros de Entrega",
        "👥 Cadastrar/Editar Operadores",
        "🦺 Cadastrar/Editar EPIs (ERP)"
    ])

    try:
        conn = conectar_banco()
        query_completa = """
            SELECT
                c.id_entrega AS "ID",
                c.id_operador AS "Cód. Op",
                COALESCE(o.nome, 'OPERADOR NÃO ENCONTRADO') AS "Nome Operador",
                COALESCE(o.centro_custo, 'NÃO DEFINIDO') AS "Centro de Custo / Setor",
                c.ca_numero AS "Código EPI (ERP)",
                c.tipo_epi AS "Descrição EPI",
                COALESCE(c.valor_unitario, 0.00)::FLOAT AS "Valor (R$)",
                c.data_entrega AS "Data Entrega",
                c.status AS "Status",
                c.observacao AS "Notas/Validações"
            FROM controle_epis c
            LEFT JOIN operadores o ON UPPER(c.id_operador) = UPPER(o.id_operador)
            ORDER BY c.id_entrega DESC
        """
        df_geral = carregar_dataframe(query_completa, conn)
        df_operadores_bd = carregar_dataframe(
            """
            SELECT
                id_operador AS "Código",
                nome AS "Nome do Operador",
                COALESCE(centro_custo, 'NÃO DEFINIDO') AS "Centro de Custo"
            FROM operadores
            ORDER BY id_operador
            """,
            conn
        )
        df_produtos_bd = carregar_dataframe(
            """
            SELECT
                id_epi AS "ID",
                COALESCE(ca_padrao, '') AS "Código EPI (ERP)",
                nome_epi AS "Descrição do EPI",
                valor_unitario::FLOAT AS "Valor Unitário (R$)"
            FROM produtos_epi
            ORDER BY nome_epi
            """,
            conn
        )
        conn.close()
    except Exception as e:
        st.error(f"Erro ao conectar ou consultar o Supabase: {e}")
        st.stop()

    # =====================================================================
    # ABA 1: HOME (INDICADORES E GRÁFICOS)
    # =====================================================================
    with aba_home:
        st.write("### 📈 Painel Visual e Filtros Analíticos de EPIs")

        if st.button("🔄 Atualizar Dados", key="btn_refresh_home"):
            st.rerun()

        df_entregues = df_geral[df_geral["Status"] ==
                                "Entregue"] if not df_geral.empty else pd.DataFrame()
        total_entregues = len(df_entregues)
        total_solicitados = len(
            df_geral[df_geral["Status"] == "Solicitado"]) if not df_geral.empty else 0
        total_operadores = len(df_operadores_bd)
        custo_total_entregue = df_entregues["Valor (R$)"].sum(
        ) if not df_entregues.empty else 0.0

        kpi1, kpi2, kpi3, kpi4 = st.columns(4)
        with kpi1:
            st.metric(label="✅ EPIs Entregues", value=total_entregues)
        with kpi2:
            st.metric(label="⏳ Solicitados", value=total_solicitados)
        with kpi3:
            st.metric(label="👷 Operadores", value=total_operadores)
        with kpi4:
            st.metric(
                label="💰 Custo Total (Entregues)",
                value=f"R$ {
                    custo_total_entregue:,.2f}".replace(
                    ",",
                    "X").replace(
                    ".",
                    ",").replace(
                    "X",
                    "."))

        st.markdown("---")

        if df_geral.empty:
            st.info(
                "Nenhum registro de EPI encontrado no banco de dados para gerar gráficos.")
        else:
            with st.expander("🔍 Filtrar Painel por Status ou Centro de Custo / Setor", expanded=True):
                c1, c2 = st.columns(2)
                with c1:
                    lista_status = ["TODOS"] + \
                        sorted(list(df_geral["Status"].unique()))
                    status_sel = st.selectbox(
                        "Selecione o Status da Entrega:",
                        lista_status,
                        key="status_home")
                with c2:
                    lista_setores_home = [
                        "TODOS"] + sorted(list(df_geral["Centro de Custo / Setor"].unique()))
                    setor_sel = st.selectbox(
                        "Filtrar por Centro de Custo / Setor:",
                        lista_setores_home,
                        key="setor_home")

            df_filtrado_home = df_geral.copy()
            if status_sel != "TODOS":
                df_filtrado_home = df_filtrado_home[df_filtrado_home["Status"] == status_sel]
            if setor_sel != "TODOS":
                df_filtrado_home = df_filtrado_home[df_filtrado_home["Centro de Custo / Setor"] == setor_sel]

            col_grafico1, col_grafico2 = st.columns(2)

            with col_grafico1:
                st.write("**📦 Distribuição por Tipo de EPI (Volumetria)**")
                contagem_epis = df_filtrado_home["Descrição EPI"].value_counts(
                )
                st.bar_chart(contagem_epis, horizontal=True, color="#3B82F6")

            with col_grafico2:
                st.write("**🏭 Custo de EPIs por Centro de Custo / Setor (R$)**")
                custo_setores = df_filtrado_home.groupby(
                    "Centro de Custo / Setor")["Valor (R$)"].sum().sort_values(ascending=False)
                st.bar_chart(custo_setores, horizontal=True, color="#10B981")

            st.markdown("---")
            st.write(
                "### 🧮 Matriz Cruzada: Quantidade de EPIs por Centro de Custo / Setor")

            if df_filtrado_home.empty:
                st.warning(
                    "Nenhum dado corresponde aos filtros selecionados acima.")
            else:
                matriz_cruzada = df_filtrado_home.pivot_table(
                    index="Descrição EPI",
                    columns="Centro de Custo / Setor",
                    values="ID",
                    aggfunc="count",
                    fill_value=0
                )
                st.dataframe(matriz_cruzada, use_container_width=True)

    # =====================================================================
    # ABA 2: REGISTRAR NOVA ENTREGA
    # =====================================================================
    with aba_cadastrar:
        if df_operadores_bd.empty:
            st.warning(
                "⚠️ Nenhum operador cadastrado. Cadastre um operador na aba 'Cadastrar/Editar Operadores' antes de registrar entregas.")
        elif df_produtos_bd.empty:
            st.warning(
                "⚠️ Nenhum EPI cadastrado. Cadastre um produto na aba 'Cadastrar/Editar EPIs (ERP)' antes de registrar entregas.")
        else:
            opcoes_operadores = {
                f"{row['Código']} - {row['Nome do Operador']} ({row['Centro de Custo']})": row["Código"]
                for _, row in df_operadores_bd.iterrows()
            }

            mapa_produtos = {
                row["Descrição do EPI"]: {
                    "codigo_erp": str(row["Código EPI (ERP)"]).strip(),
                    "valor": float(row["Valor Unitário (R$)"])
                }
                for _, row in df_produtos_bd.iterrows()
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
                        options=list(mapa_produtos.keys()),
                        format_func=lambda x: (
                            f"[{mapa_produtos[x]['codigo_erp'] or 'SEM CÓD.'}] "
                            f"{x} — R$ {mapa_produtos[x]['valor']:.2f}"
                        )
                    )
                with col2:
                    codigo_epi_input = st.text_input(
                        "Código EPI - ERP (8 números — deixe em branco para puxar do cadastro)",
                        max_chars=8
                    )
                    data_entrega = st.date_input(
                        "Data de Entrega do Equipamento",
                        value=datetime.now().date()
                    )
                    obs_epi = st.text_area(
                        "Observações Adicionais (Ex: Substituição por desgaste)"
                    )
                    st.markdown("---")
                    declarar_obrigatorio = st.checkbox(
                        "⚠️ Confirmo e declaro que o uso deste equipamento selecionado "
                        "é obrigatório e indispensável para o operador.",
                        value=False
                    )
                    btn_salvar_epi = st.form_submit_button("Confirmar e Salvar Entrega")
                    if btn_salvar_epi:
                        cod_digitado = codigo_epi_input.strip()
                        cod_cadastrado = mapa_produtos[tipo_epi]["codigo_erp"]
                        cod_final = cod_digitado if cod_digitado else cod_cadastrado
                        if not declarar_obrigatorio:
                            st.error(
                                f"❌ Ação Bloqueada: Você precisa confirmar que o uso de "
                                f"'{tipo_epi}' é OBRIGATÓRIO para registrar a entrega!"
                            )
                        elif not cod_final:
                            st.error(
                                "❌ Erro de Validação: Este EPI não possui Código EPI (ERP) cadastrado. "
                                "Informe os 8 números no campo acima ou atualize o cadastro do produto."
                            )
                        elif not validar_codigo_erp(cod_final):
                            st.error(
                                "❌ Erro de Validação: O Código EPI (ERP) deve conter exatamente "
                                "8 dígitos numéricos (ex: 10203040)."
                            )
                        else:
                            id_operador_epi = opcoes_operadores[operador_selecionado]
                            valor_epi = mapa_produtos[tipo_epi]["valor"]
                            obs_final = f"[{tipo_epi.upper()} OBRIGATÓRIO CONFIRMADO] {obs_epi}".strip()
                            conn = conectar_banco()
                            cursor = conn.cursor()
                            cursor.execute(
                                """
                                INSERT INTO controle_epis
                                    (id_operador, tipo_epi, ca_numero, valor_unitario,
                                     data_entrega, status, observacao)
                                VALUES (%s, %s, %s, %s, %s, %s, %s)
                                """,
                                (
                                    id_operador_epi,
                                    tipo_epi,
                                    cod_final,
                                    valor_epi,
                                    str(data_entrega),
                                    "Solicitado",
                                    obs_final
                                )
                            )
                            conn.commit()
                            conn.close()
                            st.success(
                                f"📦 Entrega do EPI '{tipo_epi}' "
                                f"(Cód. ERP: {cod_final} | R$ {valor_epi:.2f}) registrada com sucesso!"
                            )
                            st.rerun()
# =====================================================================
# ABA 3: CONSULTAR REGISTROS DE ENTREGA
# =====================================================================
    with aba_historico:
        st.write("### Histórico e Edição de Registros de Entrega")
        st.caption(
            "💡 Dica: Dê dois cliques na coluna 'Status' para alterá-lo. "
            "O sistema salvará na hora!"
        )
        if df_geral.empty:
            st.info("Nenhuma entrega de EPI cadastrada no sistema.")
        else:
            df_exibicao_limpa = df_geral[
                [
                    "ID",
                    "Cód. Op",
                    "Nome Operador",
                    "Centro de Custo / Setor",
                    "Código EPI (ERP)",
                    "Descrição EPI",
                    "Valor (R$)",
                    "Data Entrega",
                    "Status",
                    "Notas/Validações"
                ]
            ].copy()
            f1, f2 = st.columns(2)
            with f1:
                lista_ops = ["TODOS"] + sorted(
                    list(df_exibicao_limpa["Cód. Op"].unique())
                )
                filtro_op_epi = st.selectbox(
                    "Filtrar registros por Operador:",
                    lista_ops,
                    key="filtro_op_consulta"
                )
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
                use_container_width=True,
                hide_index=True,
                disabled=[
                    "ID",
                    "Cód. Op",
                    "Nome Operador",
                    "Centro de Custo / Setor",
                    "Código EPI (ERP)",
                    "Descrição EPI",
                    "Valor (R$)",
                    "Data Entrega",
                    "Notas/Validações"
                ],
                column_config={
                    "Valor (R$)": st.column_config.NumberColumn(
                        "Valor (R$)",
                        format="R$ %.2f"
                    ),
                    "Status": st.column_config.SelectboxColumn(
                        "Status",
                        options=["Solicitado", "Entregue", "Reprovado", "Substituído"],
                        required=True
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
                        "UPDATE controle_epis SET status = %s WHERE id_entrega = %s",
                        (row["Status"], int(row["ID"]))
                    )
                conn.commit()
                conn.close()
                st.success("Alterações de status salvas com sucesso!")
                st.rerun()

            st.markdown("---")
            st.write(
                "#### 📄 Exportar Relatório Informativo de Entregas "
                "(Base NR-06 / Consulta ERP)"
            )
            st.caption(
                "Relatório informativo de entregas para rastreabilidade e consulta "
                "detalhada do cadastro no sistema ERP."
            )
            df_exportacao = df_editado.copy()
            df_exportacao["Assinatura / Visto do Operador"] = "__________________________"
            csv_bytes = df_exportacao.to_csv(index=False, sep=";").encode("utf-8-sig")
            nome_arquivo = (
                f"relatorio_entrega_epi{filtro_op_epi}"
                f"{datetime.now().strftime('%Y%m%d')}.csv"
            )
            st.download_button(
                label="📥 Baixar Relatório de Entregas (Abrir no Excel)",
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
                            VALUES (%s, %s, %s)
                            """,
                            (novo_id, novo_nome, cc_final)
                        )
                        conn.commit()
                        st.success(
                            f"✅ Operador {novo_nome} ({novo_id}) vinculado ao setor "
                            f"'{cc_final}' com sucesso!"
                        )
                        st.rerun()
                    except IntegrityError:
                        conn.rollback()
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
                use_container_width=True,
                hide_index=True,
                disabled=["Código"],
                column_config={
                    "Centro de Custo": st.column_config.SelectboxColumn(
                        "Centro de Custo",
                        options=lista_centros_custo,
                        required=True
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
                                SET nome = %s, centro_custo = %s
                                WHERE id_operador = %s
                                """,
                                (novo_nome_limpo, novo_cc_limpo, row["Código"])
                            )
                    conn.commit()
                    st.success("Dados do operador atualizados com sucesso!")
                    st.rerun()
                finally:
                    conn.close()
# =====================================================================
# ABA 5: CADASTRAR/EDITAR PRODUTOS EPI
# =====================================================================
    with aba_produtos:
        st.write("### 🦺 Cadastro e Precificação de EPIs (Vínculo ERP)")
        with st.form("form_novo_epi", clear_on_submit=True):
            st.write("Adicionar Novo Produto EPI")
            p1, p2, p3 = st.columns([1.2, 2.3, 1])
            with p1:
                novo_cod_erp = st.text_input(
                    "Código EPI - ERP (8 números)",
                    max_chars=8
                ).strip()
            with p2:
                novo_nome_epi = st.text_input(
                    "Descrição do EPI (Ex: Luva Nitrílica)"
                ).strip()
            with p3:
                novo_valor_epi = st.number_input(
                    "Valor Unitário (R$)",
                    min_value=0.0,
                    step=0.50,
                    format="%.2f"
                )

            btn_salvar_produto = st.form_submit_button("Cadastrar EPI")
            if btn_salvar_produto:
                if not novo_cod_erp or not validar_codigo_erp(novo_cod_erp):
                    st.error(
                        "❌ Erro de Validação: O Código EPI (ERP) é obrigatório "
                        "e deve conter exatamente 8 números!"
                    )
                elif not novo_nome_epi:
                    st.error("❌ A Descrição do EPI é obrigatória!")
                else:
                    conn = conectar_banco()
                    cursor = conn.cursor()
                    try:
                        cursor.execute(
                            """
                            INSERT INTO produtos_epi (nome_epi, ca_padrao, valor_unitario)
                            VALUES (%s, %s, %s)
                            """,
                            (novo_nome_epi, novo_cod_erp, float(novo_valor_epi))
                        )
                        conn.commit()
                        st.success(
                            f"✅ EPI '{novo_nome_epi}' (Cód. ERP: {novo_cod_erp}) "
                            f"cadastrado com valor de R$ {novo_valor_epi:.2f}!"
                        )
                        st.rerun()
                    except IntegrityError:
                        conn.rollback()
                        st.error(
                            f"❌ Erro: Já existe um EPI cadastrado com a descrição "
                            f"'{novo_nome_epi}'."
                        )
                    finally:
                        conn.close()

        st.markdown("---")
        st.write("### 📝 Editar Catálogo de EPIs e Valores")
        st.caption(
            "💡 Dica: Dê dois cliques no Código EPI (8 dígitos), "
            "na descrição ou no valor unitário para atualizar."
        )
        if df_produtos_bd.empty:
            st.info("Nenhum EPI cadastrado no catálogo.")
        else:
            df_prod_base = df_produtos_bd.reset_index(drop=True)
            df_prod_editado = st.data_editor(
                df_prod_base,
                use_container_width=True,
                hide_index=True,
                disabled=["ID"],
                column_config={
                    "Código EPI (ERP)": st.column_config.TextColumn(
                        "Código EPI (ERP)",
                        max_chars=8,
                        required=True
                    ),
                    "Valor Unitário (R$)": st.column_config.NumberColumn(
                        "Valor Unitário (R$)",
                        min_value=0.0,
                        step=0.50,
                        format="R$ %.2f",
                        required=True
                    )
                },
                key="editor_produtos_epi"
            )
            alteracoes_prod = df_prod_editado[
                (df_prod_editado["Descrição do EPI"] != df_prod_base["Descrição do EPI"])
                | (df_prod_editado["Código EPI (ERP)"] != df_prod_base["Código EPI (ERP)"])
                | (
                    df_prod_editado["Valor Unitário (R$)"]
                    != df_prod_base["Valor Unitário (R$)"]
                )
            ]
            if not alteracoes_prod.empty:
                erro_validacao_tabela = False
                for _, row in alteracoes_prod.iterrows():
                    cod_editado = str(row["Código EPI (ERP)"]).strip()
                    if not validar_codigo_erp(cod_editado):
                        st.error(
                            f"❌ Erro na linha ID {row['ID']}: "
                            f"O Código EPI (ERP) '{cod_editado}' deve ter exatamente 8 números."
                        )
                        erro_validacao_tabela = True
                        break

                if not erro_validacao_tabela:
                    conn = conectar_banco()
                    cursor = conn.cursor()
                    try:
                        for _, row in alteracoes_prod.iterrows():
                            nome_limpo = str(row["Descrição do EPI"]).strip()
                            cod_limpo = str(row["Código EPI (ERP)"]).strip()
                            valor_limpo = float(row["Valor Unitário (R$)"])
                            if nome_limpo and cod_limpo:
                                cursor.execute(
                                    """
                                    UPDATE produtos_epi
                                    SET nome_epi = %s, ca_padrao = %s, valor_unitario = %s
                                    WHERE id_epi = %s
                                    """,
                                    (nome_limpo, cod_limpo, valor_limpo, int(row["ID"]))
                                )
                        conn.commit()
                        st.success("Catálogo de EPIs atualizado com sucesso!")
                        st.rerun()
                    except IntegrityError:
                        conn.rollback()
                        st.error("❌ Erro: Já existe outro EPI com essa mesma descrição.")
                    finally:
                        conn.close()
