"""Modelos de domínio (POO) e utilitários de validação e segurança."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Gera hash PBKDF2-HMAC-SHA256 com salt aleatório no formato 'salt$hash'."""
    if not password:
        raise ValueError("A senha não pode ser vazia.")
    salt_hex = salt or os.urandom(16).hex()
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        100_000,
    ).hex()
    return f"{salt_hex}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica uma senha em texto puro contra o hash armazenado no banco."""
    if not password or not stored_hash:
        return False
    if "$" in stored_hash:
        try:
            salt_hex, expected_hash = stored_hash.split("$", 1)
            candidate = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                100_000,
            ).hex()
            return hmac.compare_digest(candidate, expected_hash)
        except ValueError:
            return False
    # Fallback seguro para compatibilidade caso um registro legado use SHA-256 simples
    sha_candidate = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(sha_candidate, stored_hash)


def limpar_digitos(valor: str) -> str:
    """Remove caracteres não numéricos de uma string."""
    return re.sub(r"\D", "", valor or "")


def cpf_digitos_validos(cpf: str) -> bool:
    """Verifica os dígitos verificadores do CPF pelo algoritmo oficial módulo 11."""
    digitos = limpar_digitos(cpf)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(int(digitos[i]) * ((tamanho + 1) - i) for i in range(tamanho))
        resto = (soma * 10) % 11
        digito = 0 if resto == 10 else resto
        if digito != int(digitos[tamanho]):
            return False
    return True


def validar_e_formatar_cpf(cpf: str, exigir_digito_verificador: bool = False) -> str:
    """Valida se o CPF possui 11 dígitos válidos e o formata como 000.000.000-00."""
    digitos = limpar_digitos(cpf)
    if len(digitos) != 11:
        raise ValueError("O CPF deve conter exatamente 11 dígitos numéricos.")
    if len(set(digitos)) == 1:
        raise ValueError("CPF inválido: todos os dígitos são iguais.")
    if exigir_digito_verificador and not cpf_digitos_validos(digitos):
        raise ValueError("CPF inválido pelos dígitos verificadores.")
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def formatar_telefone(telefone: str) -> str:
    """Formata telefone brasileiro (10 ou 11 dígitos) preservando strings curtas opcionais."""
    digitos = limpar_digitos(telefone)
    if not digitos:
        return ""
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return telefone.strip()


def parse_data_br_ou_iso(valor: str, obrigatorio: bool = True) -> Optional[date]:
    """Converte string no formato DD/MM/AAAA ou YYYY-MM-DD para objeto date."""
    texto = (valor or "").strip()
    if not texto:
        if obrigatorio:
            raise ValueError("A data é obrigatória (use DD/MM/AAAA ou AAAA-MM-DD).")
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Data inválida: '{texto}'. Utilize o formato DD/MM/AAAA.")


def formatar_data_br(valor: Optional[date | datetime | str]) -> str:
    """Formata uma data para exibição brasileira DD/MM/AAAA."""
    if valor is None or valor == "":
        return ""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    try:
        parsed = parse_data_br_ou_iso(str(valor), obrigatorio=False)
        return parsed.strftime("%d/%m/%Y") if parsed else ""
    except ValueError:
        return str(valor)


def parse_float_positivo(valor: str | float | int, campo: str, permitir_zero: bool = False) -> float:
    """Converte entrada numérica com vírgula ou ponto para float validado."""
    texto = str(valor).strip().replace("R$", "").replace(" ", "").replace(",", ".")
    if not texto:
        raise ValueError(f"O campo '{campo}' é obrigatório.")
    try:
        numero = float(texto)
    except ValueError as exc:
        raise ValueError(f"O campo '{campo}' deve ser um número válido.") from exc
    if permitir_zero and numero < 0:
        raise ValueError(f"O campo '{campo}' não pode ser negativo.")
    if not permitir_zero and numero <= 0:
        raise ValueError(f"O campo '{campo}' deve ser maior que zero.")
    return round(numero, 2)


def validar_email(email: str) -> str:
    """Valida formato básico de e-mail quando informado."""
    texto = (email or "").strip()
    if not texto:
        return ""
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", texto):
        raise ValueError(f"E-mail inválido: '{texto}'.")
    return texto.lower()


@dataclass
class Usuario:
    """Representa um usuário autenticado no sistema."""

    id: Optional[int] = None
    username: str = ""
    nome_completo: str = ""
    perfil: str = "recepcao"
    ativo: bool = True
    criado_em: Optional[datetime] = None


@dataclass
class Plano:
    """Representa um plano de matrícula da academia."""

    id: Optional[int] = None
    nome: str = ""
    duracao_dias: int = 30
    valor_mensal: float = 0.0
    descricao: str = ""
    ativo: bool = True


@dataclass
class Instrutor:
    """Representa um instrutor ou professor da academia."""

    id: Optional[int] = None
    nome: str = ""
    cpf: str = ""
    especialidade: str = "Musculação"
    cref: str = ""
    telefone: str = ""
    email: str = ""
    turno: str = "Integral"
    ativo: bool = True


@dataclass
class Aluno:
    """Representa um aluno matriculado na academia."""

    id: Optional[int] = None
    nome: str = ""
    cpf: str = ""
    data_nascimento: Optional[date] = None
    telefone: str = ""
    email: str = ""
    plano_id: Optional[int] = None
    plano_nome: str = ""
    instrutor_id: Optional[int] = None
    instrutor_nome: str = ""
    data_matricula: Optional[date] = None
    status: str = "Ativo"
    peso_kg: Optional[float] = None
    altura_cm: Optional[float] = None
    objetivo: str = "Hipertrofia"
    observacoes: str = ""

    @property
    def imc(self) -> Optional[float]:
        """Calcula o Índice de Massa Corporal (IMC) do aluno."""
        if not self.peso_kg or not self.altura_cm or self.altura_cm <= 0:
            return None
        altura_m = self.altura_cm / 100.0
        return round(self.peso_kg / (altura_m * altura_m), 1)

    @property
    def classificacao_imc(self) -> str:
        """Retorna a classificação do IMC segundo referência padrão."""
        valor = self.imc
        if valor is None:
            return "Não informado"
        if valor < 18.5:
            return "Abaixo do peso"
        if valor < 25.0:
            return "Peso normal"
        if valor < 30.0:
            return "Sobrepeso"
        if valor < 35.0:
            return "Obesidade Grau I"
        if valor < 40.0:
            return "Obesidade Grau II"
        return "Obesidade Grau III"


@dataclass
class Pagamento:
    """Representa uma mensalidade ou pagamento de aluno."""

    id: Optional[int] = None
    aluno_id: int = 0
    aluno_nome: str = ""
    plano_id: Optional[int] = None
    plano_nome: str = ""
    competencia: str = ""  # Ex: 2026-11
    valor: float = 0.0
    data_vencimento: Optional[date] = None
    data_pagamento: Optional[date] = None
    forma_pagamento: str = "PIX"
    status: str = "Pendente"
    observacoes: str = ""


@dataclass
class Treino:
    """Representa uma ficha de treino prescrita a um aluno."""

    id: Optional[int] = None
    aluno_id: int = 0
    aluno_nome: str = ""
    instrutor_id: Optional[int] = None
    instrutor_nome: str = ""
    nome_ficha: str = ""
    objetivo: str = "Hipertrofia"
    divisao: str = "ABC"
    dias_semana: str = "Seg / Qua / Sex"
    exercicios: str = ""
    ativo: bool = True
    criado_em: Optional[datetime] = None


@dataclass
class Frequencia:
    """Representa um registro de check-in / presença de aluno na academia."""

    id: Optional[int] = None
    aluno_id: int = 0
    aluno_nome: str = ""
    data_hora: Optional[datetime] = None
    observacao: str = ""
