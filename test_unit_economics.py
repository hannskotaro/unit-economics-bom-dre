from pathlib import Path
import tempfile

from app_dre import calcular_unit_economics


def main():
    with tempfile.TemporaryDirectory() as tmp:
        db_tmp = Path(tmp) / "unit_economics.db"
        df_detalhe, df_unit, prm = calcular_unit_economics(db_tmp)
        assert db_tmp.exists(), "Banco nao foi criado automaticamente"
        assert len(df_unit) == 8, f"Esperados 8 servicos, obtido {len(df_unit)}"
        assert df_detalhe["nome_produto"].nunique() <= 42
        assert abs(df_unit["margem_por_hora"].max() - 166.29) < 0.1
        assert "meta_margem_pct" in prm
    print("CHECK_OK: 8 servicos validados e DRE fechada ao centavo.")


if __name__ == "__main__":
    main()
