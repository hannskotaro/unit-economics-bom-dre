from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).with_name("unit_economics.db")


def criar_banco(db_path: Path = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite ignora FKs sem isso
    cursor = conn.cursor()

    # preco_embalagem = preco da embalagem inteira; tamanho_embalagem = unidades nela (1 para item inteiro).
    cursor.executescript("""
        DROP TABLE IF EXISTS ficha_tecnica_servico;
        DROP TABLE IF EXISTS insumos_estetica;
        DROP TABLE IF EXISTS catalogo_servicos;
        DROP TABLE IF EXISTS parametros;
        CREATE TABLE insumos_estetica (
            id_produto INTEGER PRIMARY KEY, nome_produto TEXT NOT NULL, categoria TEXT,
            preco_embalagem REAL NOT NULL CHECK (preco_embalagem >= 0), unidade_medida TEXT,
            tamanho_embalagem REAL NOT NULL CHECK (tamanho_embalagem > 0)
        );
        CREATE TABLE catalogo_servicos (
            id_servico INTEGER PRIMARY KEY, nome_servico TEXT NOT NULL, categoria_servico TEXT,
            preco_venda REAL NOT NULL CHECK (preco_venda > 0),
            tempo_estimado_horas REAL NOT NULL CHECK (tempo_estimado_horas > 0)
        );
        CREATE TABLE ficha_tecnica_servico (
            id_servico INTEGER NOT NULL, id_produto INTEGER NOT NULL,
            quantidade_utilizada REAL NOT NULL CHECK (quantidade_utilizada > 0),
            PRIMARY KEY (id_servico, id_produto),
            FOREIGN KEY(id_servico) REFERENCES catalogo_servicos(id_servico),
            FOREIGN KEY(id_produto) REFERENCES insumos_estetica(id_produto)
        );
        CREATE TABLE parametros (chave TEXT PRIMARY KEY, valor REAL NOT NULL, descricao TEXT);
    """)

    # Premissas CLT / Simples Nacional Anexo III para simulacao base.
    parametros = [
        ("salario_fixo", 1800.00, "Salario fixo mensal do detailer (R$)"),
        ("comissao_pct", 0.10, "Comissao sobre MC antes da MO (preco - DAS - insumos)"),
        ("encargos_fator", 1.33, "Fator de encargos CLT no Simples: 13o, ferias+1/3, FGTS, provisao multa"),
        ("dsr_fator", 1.17, "Fator DSR incidente sobre a comissao"),
        ("das_pct", 0.06, "Aliquota efetiva do DAS (6% faixa 1; ~8,6% perto de R$ 360k/ano)"),
        ("horas_contratadas_mes", 191.0, "Horas contratadas por mes (44h semanais)"),
        ("ocupacao_esperada", 0.75, "Fracao das horas contratadas efetivamente produtivas"),
        ("meta_margem_pct", 0.30, "Meta minima de margem apos DAS, insumos e mao de obra"),
    ]
    cursor.executemany("INSERT INTO parametros VALUES (?, ?, ?)", parametros)

    insumos = [
        (1, "Vitrificador de Pintura Gyeon Quartz Syncro", "Proteção (Pintura)", 1179.47, "Frasco (ml)", 50.00),
        (2, "Composto Polidor Corte Menzerna 400", "Polimento", 129.90, "Frasco (ml)", 250.00),
        (3, "Composto Polidor Médio Medium Cut Polish Menzerna 2500", "Polimento", 108.47, "Frasco (ml)", 250.00),
        (4, "Boina de Lã Branca Lincoln (Corte)", "Acessório (Consumo)", 85.00, "Unidade", 1.00),
        (5, "Desengraxante IPA Protelim (Revelador de Hologramas)", "Preparação", 189.90, "Litro (ml)", 5000.00),
        (6, "V-MOL Lava Autos Desincrustante Vonixx", "Lavagem", 109.90, "Litro (ml)", 5000.00),
        (7, "Limpador Multiuso APC Koch Chemie Green Star", "Limpeza Interna", 191.00, "Litro (ml)", 1000.00),
        (8, "Condicionador de Plásticos Internos Intense Vonixx", "Acabamento", 84.90, "Frasco (ml)", 1500.00),
        (9, "Película de Proteção PPF QUADFILM LD-U18 Covestro", "Proteção Física", 4499.99, "Metro", 15.00),
        (10, "Verniz de Motor Vonixx", "Acabamento", 102.90, "Frasco (ml)", 1500.00),
        (11, "Descontaminante Ferroso Iron Z", "Descontaminação", 54.90, "Litro (ml)", 1000.00),
        (12, "Shampoo Neutro CarPro Reset", "Lavagem", 205.07, "Frasco (ml)", 500.00),
        (13, "Shampoo Ácido Acidus PRO Vonixx", "Lavagem", 53.90, "Litro (ml)", 1500.00),
        (14, "Good Zilla Removedor de Cola e Piche", "Descontaminação", 53.90, "Frasco (ml)", 500.00),
        (15, "Clay Bar Pad Vonixx", "Descontaminação", 38.90, "Unidade", 1.00),
        (16, "Lubrificante de Clay Bar V-Lub Vonixx", "Descontaminação", 40.00, "Litro (ml)", 1000.00),
        (17, "Menzerna Lustrador Super Finish Plus 3800", "Polimento", 99.20, "Frasco (ml)", 250.00),
        (18, "One Step Autoamerica Polidor de Corte, Lustro e Proteção", "Polimento", 82.71, "Frasco (ml)", 1000.00),
        (19, "Boina de Espuma Média (Refino)", "Acessório (Consumo)", 62.90, "Unidade", 1.00),
        (20, "Boina de Espuma Macia (Lustro)", "Acessório (Consumo)", 62.90, "Unidade", 1.00),
        (21, "Boina de Microfibra (Corte Pesado)", "Acessório (Consumo)", 56.88, "Unidade", 1.00),
        (22, "Carnaúba Hybrid Wax Cera Vonixx", "Proteção (Pintura)", 42.90, "Frasco (ml)", 120.00),
        (23, "Selante Sintético de Pintura V80 Vonixx", "Proteção (Pintura)", 63.90, "Frasco (ml)", 500.00),
        (24, "Vitrificador de Plásticos Externos V-PLASTIC", "Proteção (Plásticos)", 64.90, "Frasco (ml)", 20.00),
        (25, "Vitrificador de Vidros Soft99 Glaco", "Proteção (Vidros)", 129.99, "Frasco (ml)", 110.00),
        (26, "Vitrificador de Couro V-LEATHER Vonixx", "Proteção (Couro)", 132.90, "Frasco (ml)", 50.00),
        (27, "Limpador de Couro Específico HIGICOURO", "Limpeza Interna", 27.90, "Frasco (ml)", 500.00),
        (28, "Hidratante de Couro Premium HIDRACOURO", "Acabamento", 41.90, "Frasco (ml)", 500.00),
        (29, "Limpa Vidros Profissional Glazy Anti fog", "Acabamento", 54.79, "Litro (ml)", 1000.00),
        (30, "Condicionador de Pneus Octo Shield Dub Boyz", "Acabamento", 42.90, "Litro (ml)", 500.00),
        (31, "Limpador Pneus e Borrachas D-Ret Dub Boyz", "Lavagem", 39.90, "Litro (ml)", 1500.00),
        (32, "Toalha para Enxugar Amarela Meguiars", "Acessório (Consumo)", 120.00, "Unidade", 1.00),
        (33, "Toalha Microfibra Sem Costura 350gsm Vonixx", "Acessório (Consumo)", 15.00, "Unidade", 1.00),
        (34, "Pano Microfibra Acabamento Ultra Fino", "Acessório (Consumo)", 29.90, "Unidade", 1.00),
        (35, "Kit 5 Pincéis Detalhamento Interno Vonixx", "Acessório (Consumo)", 70.90, "Unidade", 1.00),
        (36, "Kit 5 Pincéis Detalhamento Externo Vonixx", "Acessório (Consumo)", 70.90, "Unidade", 1.00),
        (37, "Fita Crepe Automotiva (Mascaramento)", "Acessório (Consumo)", 6.00, "Rolo", 1.00),
        (38, "Máscara de Proteção (Vapores Orgânicos)", "EPI (Consumo)", 139.99, "Unidade", 1.00),
        (39, "Luva Nitrilica Preta Cx 100un Medix", "EPI (Consumo)", 29.99, "Caixa", 100.00),
        (40, "Chrome Metal Polish Polidor de Metais", "Acabamento", 69.99, "Grama", 150.00),
        (41, "Sistema VSC (Extractus, Bactran e Sanitizante)", "Acabamento", 123.70, "Frasco (ml)", 500.00),
        (42, "Removedor de Chuva Ácida Prizm Vonixx", "Descontaminação", 35.90, "Frasco (ml)", 500.00),
    ]
    cursor.executemany("INSERT INTO insumos_estetica VALUES (?, ?, ?, ?, ?, ?)", insumos)

    servicos = [
        (101, "Lavagem Técnica Detalhada", "Giro", 180.00, 2.0),
        (102, "Descontaminação e Cristalização de Vidros", "Proteção", 250.00, 1.5),
        (103, "Higienização Interna Profunda", "Interiores", 450.00, 4.0),
        (104, "Tratamento e Vitrificação de Couro", "Interiores Premium", 600.00, 3.0),
        (105, "Polimento Comercial (One-Step) + Selante", "Intermediário", 750.00, 5.0),
        (106, "Polimento Técnico + Vitrificação Pintura", "Premium", 2800.00, 14.0),
        (107, "Lavagem Técnica de Motor", "Técnico", 250.00, 1.5),
        (108, "Instalação PPF Frontal", "Ultra Premium", 4500.00, 16.0),
    ]
    cursor.executemany("INSERT INTO catalogo_servicos VALUES (?, ?, ?, ?, ?)", servicos)

    ficha_tecnica = [
        (101, 12, 40.0), (101, 6, 100.0), (101, 31, 150.0), (101, 7, 100.0), (101, 30, 40.0), (101, 8, 30.0),
        (101, 29, 40.0), (101, 22, 15.0), (101, 32, 0.05), (101, 36, 0.10), (101, 39, 2.0), (101, 40, 10.0),
        (102, 42, 30.0), (102, 29, 50.0), (102, 25, 15.0), (102, 33, 2.0), (102, 39, 2.0),
        (103, 7, 150.0), (103, 41, 60.0), (103, 35, 0.10), (103, 33, 3.0), (103, 38, 0.10), (103, 39, 4.0),
        (104, 27, 80.0), (104, 28, 50.0), (104, 26, 25.0), (104, 34, 1.0),
        (105, 13, 100.0), (105, 11, 100.0), (105, 15, 0.20), (105, 16, 50.0), (105, 37, 0.50), (105, 18, 100.0),
        (105, 23, 40.0), (105, 19, 0.50), (105, 24, 10.0), (105, 33, 4.0),
        (106, 11, 150.0), (106, 14, 100.0), (106, 15, 0.50), (106, 16, 100.0), (106, 37, 1.50), (106, 2, 70.0),
        (106, 3, 50.0), (106, 17, 40.0), (106, 5, 250.0), (106, 1, 30.0), (106, 4, 1.0), (106, 21, 0.5),
        (106, 20, 0.5), (106, 38, 0.20), (106, 39, 6.0), (106, 34, 3.0),
        (107, 7, 120.0), (107, 10, 80.0), (107, 36, 0.20),
        (108, 9, 2.5), (108, 12, 30.0),
    ]
    cursor.executemany("INSERT INTO ficha_tecnica_servico VALUES (?, ?, ?)", ficha_tecnica)

    assert not cursor.execute("PRAGMA foreign_key_check").fetchall(), "Violacao de FK"
    assert not cursor.execute(
        "SELECT 1 FROM catalogo_servicos WHERE id_servico NOT IN (SELECT id_servico FROM ficha_tecnica_servico)"
    ).fetchall(), "Servico sem ficha tecnica"

    conn.commit()
    conn.close()


if __name__ == "__main__":
    criar_banco()
    print(f"Banco gerado em {DB_PATH}")
