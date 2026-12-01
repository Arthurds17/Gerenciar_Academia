# 🏋️ IronPulse Academy — Gerenciador de Academia

Aplicação desktop desenvolvida em **Python** com **Tkinter**, banco de dados **MySQL**, gráficos interativos com **Matplotlib**, registro de erros em **`error.log`** e arquitetura baseada em **Programação Orientada a Objetos (POO)**.

---

## 📁 Estrutura do Projeto

```text
gerenciador_academia/
├── main.py               # Ponto de entrada da aplicação
├── config.py             # Configurações globais, paleta e persistência MySQL (config.json)
├── logger.py             # Classe Logger responsável pelo registro em error.log
├── models.py             # Classes de domínio (Aluno, Plano, Instrutor, Pagamento, Treino, Frequencia, Usuario) e validações
├── database.py           # Classe DatabaseManager (conexão MySQL, inicialização e CRUD completo)
├── charts.py             # Classe ChartManager (gráficos Matplotlib integrados ao Tkinter)
├── reports.py            # Classe ReportGenerator (exportação de relatórios TXT e CSV)
├── gui.py                # Controlador AppGUI e janelas LoginWindow, ConfigMySQLDialog e MainWindow
├── schema.sql            # Script SQL de criação do banco academia_db, tabelas e dados iniciais (seed)
├── requirements.txt      # Dependências externas do projeto
├── error.log             # Arquivo de registro de logs e erros
├── views/                # Módulos das telas do painel principal
│   ├── base.py           # Classe BaseView e componentes visuais reutilizáveis
│   ├── dashboard_view.py # KPIs em tempo real, gráficos Matplotlib e exportações
│   ├── alunos_view.py    # CRUD de Alunos + cálculo automático de IMC + check-in rápido
│   ├── planos_view.py    # CRUD de Planos de assinatura
│   ├── instrutores_view.py # CRUD de Instrutores
│   ├── pagamentos_view.py  # CRUD de Mensalidades + baixa rápida + geração em lote
│   ├── treinos_view.py   # CRUD de Fichas de Treino + Controle de Frequência/Check-in
│   └── sistema_view.py   # CRUD de Usuários (admin) e visualizador do arquivo error.log
└── tests/
    └── test_app.py       # Testes automatizados da aplicação
```

---

## ⚙️ Pré-requisitos e Instalação

1. **Python 3.10+** (com Tkinter incluso)
2. **MySQL Server 8.0+** (local ou remoto)
3. Instale as dependências Python:

```bash
pip install -r requirements.txt
```

---

## 🗄️ Banco de Dados (Modo Híbrido: MySQL + Local Embutido)

O sistema possui arquitetura híbrida para funcionar tanto com **MySQL** (exigido no trabalho) quanto **fora da caixa em qualquer computador**, sem precisar configurar servidor externo:

- **Modo Automático (padrão):** ao abrir o app, tenta conectar ao servidor **MySQL**; caso o MySQL não esteja instalado ou configurado na máquina, ativa automaticamente o **Banco Local Embutido (`academia.db` via SQLite)** dentro da própria pasta do projeto, já populado e pronto para uso.
- **Modo Local Embutido (SQLite):** todos os dados ficam armazenados no arquivo `academia.db` dentro do app, sem senha ou servidor externo.
- **Modo MySQL:** para conectar ao **MySQL Server 8.0 / Workbench**, clique em **`⚙️ Configurar Banco (Local / MySQL)`** na tela de Login, selecione **Servidor MySQL**, informe host/porta/usuário/senha e clique em **`💾 Salvar e Inicializar`** — ou execute [`schema.sql`](schema.sql) diretamente no MySQL Workbench.

---

## 🔐 Credenciais de Acesso Padrão

| Usuário    | Senha      | Perfil        |
|------------|------------|---------------|
| `admin`    | `admin123` | Administrador |
| `recepcao` | `123456`   | Recepção      |

---

## ▶️ Execução

```bash
python main.py
```

Para executar os testes automatizados:

```bash
python -m unittest discover -s tests -v
```
