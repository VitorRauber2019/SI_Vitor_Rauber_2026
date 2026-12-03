import datetime
import os
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv
from supabase import Client, create_client

# Carrega as variáveis do ficheiro .env
load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")
supabase_client: Client = create_client(url, key) if url and key else None


class ContaPagarService:
    """Contas a pagar: parcelas das compras lançadas (tabela 'compras_parcelas').

    A baixa (pagamento) e o estorno são feitos pelas funções SQL 'baixar_parcela' e
    'estornar_parcela'. Compras com parcela paga não podem ser canceladas.
    """

    TABELA_PARCELAS = "compras_parcelas"

    def __init__(self, client: Optional[Client] = None):
        self.supabase = client if client else supabase_client

    @staticmethod
    def _mensagem_erro(e: Exception) -> str:
        """Extrai a mensagem amigável de um erro do PostgREST."""
        if e.args and isinstance(e.args[0], dict) and e.args[0].get("message"):
            return e.args[0]["message"]
        return getattr(e, "message", None) or str(e)

    def listar(
        self,
        situacao: Optional[str] = None,
        venc_de: Optional[datetime.date] = None,
        venc_ate: Optional[datetime.date] = None,
    ) -> List[Dict[str, Any]]:
        """Lista as parcelas de compras lançadas (compras canceladas ficam de fora).

        situacao: 'ABERTA', 'PAGA' ou None (todas).
        """
        try:
            query = (
                self.supabase.table(self.TABELA_PARCELAS)
                .select(
                    "*, compras!inner(fornecedor_nome, situacao, data_emissao, "
                    "condicao_pagamento, condicao_pagamento_id)"
                )
                .eq("compras.situacao", "LANCADA")
            )
            if situacao:
                query = query.eq("situacao", situacao)
            if venc_de:
                query = query.gte("vencimento", str(venc_de))
            if venc_ate:
                query = query.lte("vencimento", str(venc_ate))

            response = query.order("vencimento").order("numero_parcela").execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"Erro ao listar contas a pagar: {str(e)}")
            return []

    def percentuais_condicao(self, condicao_pagamento_id: Optional[int]) -> Dict[str, float]:
        """Percentuais de juros (ao mês), multa e desconto da condição de pagamento."""
        vazio = {"juros": 0.0, "multa": 0.0, "desconto": 0.0}
        if not condicao_pagamento_id:
            return vazio
        try:
            res = (
                self.supabase.table("condicao_pagamento")
                .select("percentual_juros, percentual_multa, percentual_desconto")
                .eq("id", condicao_pagamento_id)
                .execute()
            )
            if not res.data:
                return vazio
            c = res.data[0]
            return {
                "juros": float(c.get("percentual_juros") or 0),
                "multa": float(c.get("percentual_multa") or 0),
                "desconto": float(c.get("percentual_desconto") or 0),
            }
        except Exception as e:
            print(f"Erro ao obter percentuais da condição: {str(e)}")
            return vazio

    def baixar(self, parcela_id: int, dados: Dict[str, Any]) -> Tuple[bool, Any]:
        """Dá baixa (pagamento) na parcela."""
        try:
            res = self.supabase.rpc(
                "baixar_parcela",
                {
                    "p_id": parcela_id,
                    "p_data_pagamento": str(dados["data_pagamento"]),
                    "p_juros": dados.get("juros", 0),
                    "p_multa": dados.get("multa", 0),
                    "p_desconto": dados.get("desconto", 0),
                    "p_forma": dados.get("forma_pagamento"),
                    "p_observacao": dados.get("observacao"),
                },
            ).execute()
            return True, res.data
        except Exception as e:
            return False, self._mensagem_erro(e)

    def estornar(self, parcela_id: int) -> Tuple[bool, Any]:
        """Desfaz a baixa da parcela (volta para em aberto)."""
        try:
            self.supabase.rpc("estornar_parcela", {"p_id": parcela_id}).execute()
            return True, "Baixa estornada com sucesso."
        except Exception as e:
            return False, self._mensagem_erro(e)
