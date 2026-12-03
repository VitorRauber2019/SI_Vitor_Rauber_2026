# Beauty Styles – Sistema de Gestão

Sistema de gestão desenvolvido em **Python + Streamlit** com banco de dados **PostgreSQL (Supabase)**. Ele reúne os cadastros básicos de um negócio de beleza (clientes, produtos, serviços, fornecedores, transportadoras etc.) e o lançamento de compras, com controle de estoque e custo dos produtos.

> Projeto da disciplina de Sistemas de Informação – 2026.

---

## Tecnologias

- [Python 3.12](https://www.python.org/)
- [Streamlit](https://streamlit.io/) – interface web (app multipágina)
- [Supabase](https://supabase.com/) / PostgreSQL – banco de dados (cliente `supabase-py`)
- [python-dotenv](https://pypi.org/project/python-dotenv/) – leitura das variáveis de ambiente
- [pandas](https://pandas.pydata.org/) – exibição de tabelas

## Funcionalidades

| Módulo | Página |
| --- | --- |
| Países, Estados e Cidades | `pages/pais.py`, `pages/estados.py`, `pages/cidades.py` |
| Categorias, Marcas e Unidades de Medida | `pages/categorias.py`, `pages/marca.py`, `pages/unidades.py` |
| Produtos | `pages/produto.py` |
| Serviços (com insumos) | `pages/servicos.py` |
| Clientes (com validação de CPF) | `pages/clientes.py` |
| Fornecedores | `pages/fornecedores.py` |
| Transportadoras e Veículos | `pages/transportadoras.py`, `pages/veiculos.py` |
| Formas de Pagamento | `pages/forma_pagamento.py` |
| Condições de Pagamento (com parcelas) | `pages/condicao_pagamento.py` |
| Cadastro de Compras | `pages/cadastro_compra.py` |
| Contas a Pagar (baixa e estorno das parcelas das compras) | `pages/contas_pagar.py` |

Comportamentos gerais:

- **Cadastro, edição e exclusão lógica (soft delete)** nos cadastros.
- Campos de texto são **salvos em maiúsculo** no banco.
- **Compras** atualizam o estoque (`quantidade_atual`) e o custo (`valor_compra`) dos produtos e geram as parcelas conforme a condição de pagamento. Uma compra pode ser cancelada, revertendo estoque e custo.
- **Contas a Pagar** lista as parcelas das compras lançadas e permite dar baixa (data, juros, multa, desconto e forma de pagamento, com juros/multa/desconto sugeridos pela condição de pagamento) ou estornar a baixa. Uma compra com **qualquer parcela paga não pode ser cancelada** (validado na tela e no banco).
- O custo e o estoque do produto **só podem ser alterados pelo lançamento/cancelamento de compras** (protegido por trigger no banco).

## Estrutura do projeto

```
projeto_pratica/
├── main.py                 # Página inicial do Streamlit
├── pages/                  # Telas do sistema (uma por cadastro)
├── services/               # Regras de acesso ao Supabase, uma classe por entidade
├── database/
│   ├── connection.py       # Cria o cliente Supabase a partir do .env
│   └── criacaoDB.sql       # Script de criação completa do banco
└── utils/                  # Funções auxiliares (inputs, validação de CPF, UI de veículos)
```

## Banco de dados

O script [`database/criacaoDB.sql`](database/criacaoDB.sql) cria todo o schema `public`:

- **Tabelas:** `pais`, `estado`, `cidade`, `categoria`, `marca`, `unidade_medida`, `produto`, `forma_pagamento`, `condicao_pagamento`, `condicao_pagamento_parcelas`, `cliente`, `servico`, `servico_insumo`, `transportadoras`, `veiculos`, `fornecedores`, `compras`, `compras_itens`, `compras_parcelas`.
- **Triggers:** atualização automática das datas de alteração e `proteger_custo_produto` (impede alterar custo/estoque fora das compras).
- **Funções (RPC):** `lancar_compra(p_compra, p_itens, p_parcelas)` e `cancelar_compra(...)`, chamadas pela tela de compras, e `baixar_parcela(...)` / `estornar_parcela(p_id)`, chamadas pela tela de Contas a Pagar.

Para executar:

- **Supabase:** abra o *SQL Editor* do projeto, cole o conteúdo do arquivo e execute.
- **PostgreSQL local:**

  ```bash
  psql -d <nome_do_banco> -f database/criacaoDB.sql
  ```

O script pode ser executado mais de uma vez (`IF NOT EXISTS` / `OR REPLACE`). Para recriar tudo do zero, descomente o bloco **LIMPEZA** no início do arquivo – **isso apaga todas as tabelas e dados**.

## Como executar

1. **Clone o repositório**

   ```bash
   git clone https://github.com/VitorRauber2019/SI_Vitor_Rauber_2026.git
   cd SI_Vitor_Rauber_2026
   ```

2. **Crie e ative um ambiente virtual**

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux/macOS
   source venv/bin/activate
   ```

3. **Instale as dependências**

   ```bash
   pip install streamlit supabase python-dotenv pandas
   ```

4. **Configure o `.env`** na raiz do projeto com os dados do seu projeto Supabase (*Project Settings → API*):

   ```env
   SUPABASE_URL=https://<seu-projeto>.supabase.co
   SUPABASE_KEY=<sua-chave>
   ```

   O `.env` está no `.gitignore` e não deve ser versionado.

5. **Crie o banco** executando o `database/criacaoDB.sql` (veja a seção acima).

6. **Inicie a aplicação**

   ```bash
   streamlit run main.py
   ```

   O sistema abre em `http://localhost:8501`. Use o menu lateral para navegar entre os cadastros.

## Fluxo de desenvolvimento

- Cada funcionalidade é feita em uma branch própria (`feat/...` ou `fix/...`) e integrada à `main` por Pull Request.
- Mensagens de commit seguem o padrão `feat: ...`, `fix: ...`, `refactor: ...`, `doc: ...`.

## Autor

**Vitor Rauber** – [@VitorRauber2019](https://github.com/VitorRauber2019)
