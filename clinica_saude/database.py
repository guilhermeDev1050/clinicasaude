"""Armazenamento local e operações de agenda da Clínica Saúde Integrada."""

from __future__ import annotations

import copy
import json
import threading
import unicodedata
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SEED_PATH = PROJECT_ROOT / "data" / "clinic_seed.json"
DEFAULT_RUNTIME_PATH = PROJECT_ROOT / "data" / "agenda_runtime.json"

SPECIALTY_ALIASES: dict[str, str] = {
    "cardio": "cardiologia",
    "cardiologista": "cardiologia",
    "clinico geral": "clinica medica",
    "clinica geral": "clinica medica",
    "clinica medica": "clinica medica",
    "dermato": "dermatologia",
    "dermatologista": "dermatologia",
    "ortopedista": "ortopedia",
    "pediatra": "pediatria",
    "neuro": "neurologia",
    "neurologista": "neurologia",
    "gastro": "gastroenterologia",
    "gastroenterologista": "gastroenterologia",
}

INSURANCE_ALIASES: dict[str, str] = {
    "bradesco": "bradesco saude",
    "bradesco saude": "bradesco saude",
    "sulamerica": "sulamerica",
    "sul america": "sulamerica",
    "unimed": "unimed",
    "amil": "amil",
    "particular": "particular",
    "sem convenio": "particular",
    "privado": "particular",
}


def _normalize(text: str) -> str:
    """Remove acentos, converte para minúsculas e normaliza espaços."""
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(without_accents.split())


def _canonical_specialty(especialidade: str) -> str:
    norm = _normalize(especialidade)
    return SPECIALTY_ALIASES.get(norm, norm)


def _canonical_insurance(convenio: str) -> str:
    norm = _normalize(convenio)
    return INSURANCE_ALIASES.get(norm, norm)


def _doctor_matches(query: str, doctor_name: str) -> bool:
    """Compara nomes de médicos ignorando prefixos Dr./Dra. e acentuação."""
    q_norm = _normalize(query)
    d_norm = _normalize(doctor_name)
    if not q_norm:
        return False
    if q_norm == d_norm:
        return True
    d_no_title = d_norm.removeprefix("dra. ").removeprefix("dr. ").strip()
    q_no_title = q_norm.removeprefix("dra. ").removeprefix("dr. ").strip()
    return q_no_title == d_no_title or q_no_title in d_no_title


class ClinicStore:
    """Gerencia especialistas, horários disponíveis e agendamentos da clínica."""

    def __init__(
        self,
        seed_path: Path | None = None,
        runtime_path: Path | None = None,
        persist: bool = True,
    ) -> None:
        self.seed_path = seed_path or DEFAULT_SEED_PATH
        self.runtime_path = runtime_path or DEFAULT_RUNTIME_PATH
        self.persist = persist
        self._lock = threading.Lock()
        self._data: dict[str, Any] = self._load_initial_data()

    def _load_initial_data(self) -> dict[str, Any]:
        source = (
            self.runtime_path
            if self.persist and self.runtime_path.exists()
            else self.seed_path
        )
        with source.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _save(self) -> None:
        if not self.persist:
            return
        self.runtime_path.parent.mkdir(parents=True, exist_ok=True)
        with self.runtime_path.open("w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def reset(self) -> None:
        """Restaura a agenda para o estado inicial do arquivo seed."""
        with self._lock:
            with self.seed_path.open("r", encoding="utf-8") as f:
                self._data = json.load(f)
            if self.persist and self.runtime_path.exists():
                self.runtime_path.unlink()

    def _find_doctor(self, medico: str) -> dict[str, Any] | None:
        for doc in self._data["especialistas"]:
            if _doctor_matches(medico, doc["medico"]):
                return doc
        return None

    def _match_insurance(self, doc: dict[str, Any], convenio: str) -> str | None:
        target = _canonical_insurance(convenio)
        for accepted in doc["convenios"]:
            if _canonical_insurance(accepted) == target:
                return accepted
        return None

    def consultar_especialistas(
        self, especialidade: str, convenio: str
    ) -> list[dict[str, Any]]:
        """Retorna especialistas da área informada que aceitam o convênio e possuem agenda."""
        target_spec = _canonical_specialty(especialidade)
        conv_norm = _normalize(convenio)
        listar_todos_convenios = conv_norm in {"", "todos", "qualquer"}
        with self._lock:
            resultado: list[dict[str, Any]] = []
            for doc in self._data["especialistas"]:
                if _canonical_specialty(doc["especialidade"]) != target_spec:
                    continue
                if not listar_todos_convenios and self._match_insurance(doc, convenio) is None:
                    continue
                horarios = sorted(doc["horarios_disponiveis"])
                resultado.append(
                    {
                        "medico": doc["medico"],
                        "crm": doc["crm"],
                        "especialidade": doc["especialidade"],
                        "convenios_aceitos": list(doc["convenios"]),
                        "horarios_disponiveis": horarios,
                    }
                )
            return resultado

    def agendar_consulta(
        self, paciente: str, medico: str, data_hora: str, convenio: str
    ) -> dict[str, Any]:
        """Valida disponibilidade, registra a consulta e sugere próximo horário em conflitos."""
        paciente_clean = paciente.strip()
        data_hora_clean = " ".join(data_hora.strip().split())
        if not paciente_clean or not medico.strip() or not data_hora_clean or not convenio.strip():
            return {
                "sucesso": False,
                "erro": "Todos os campos (paciente, médico, data/hora e convênio) são obrigatórios.",
                "proximo_horario_disponivel": None,
            }

        with self._lock:
            doc = self._find_doctor(medico)
            if doc is None:
                return {
                    "sucesso": False,
                    "erro": f"Médico '{medico}' não encontrado no corpo clínico.",
                    "medicos_disponiveis": [d["medico"] for d in self._data["especialistas"]],
                    "proximo_horario_disponivel": None,
                }

            matched_convenio = self._match_insurance(doc, convenio)
            if matched_convenio is None:
                return {
                    "sucesso": False,
                    "erro": (
                        f"O(a) {doc['medico']} não atende pelo convênio '{convenio}'. "
                        f"Convênios aceitos: {', '.join(doc['convenios'])}."
                    ),
                    "convenios_aceitos": list(doc["convenios"]),
                    "proximo_horario_disponivel": None,
                }

            horarios = sorted(doc["horarios_disponiveis"])
            if data_hora_clean not in horarios:
                ocupado = any(
                    ag["medico"] == doc["medico"]
                    and ag["data_hora"] == data_hora_clean
                    and ag["status"] == "confirmado"
                    for ag in self._data["agendamentos"]
                )
                proximo = next(
                    (h for h in horarios if h > data_hora_clean),
                    horarios[0] if horarios else None,
                )
                motivo = (
                    f"O horário {data_hora_clean} com {doc['medico']} já está ocupado."
                    if ocupado
                    else f"O horário {data_hora_clean} não está disponível na agenda de {doc['medico']}."
                )
                return {
                    "sucesso": False,
                    "erro": motivo,
                    "motivo": "horario_ocupado" if ocupado else "horario_indisponivel",
                    "medico": doc["medico"],
                    "proximo_horario_disponivel": proximo,
                    "horarios_disponiveis": horarios,
                }

            doc["horarios_disponiveis"].remove(data_hora_clean)
            seq = self._data.get("proximo_sequencial", len(self._data["agendamentos"]) + 1)
            protocolo = f"CSI-2026-{seq:04d}"
            self._data["proximo_sequencial"] = seq + 1

            agendamento = {
                "protocolo": protocolo,
                "paciente": paciente_clean,
                "medico": doc["medico"],
                "especialidade": doc["especialidade"],
                "data_hora": data_hora_clean,
                "convenio": matched_convenio,
                "status": "confirmado",
            }
            self._data["agendamentos"].append(agendamento)
            self._save()

            return {
                "sucesso": True,
                **copy.deepcopy(agendamento),
                "mensagem": (
                    f"Consulta confirmada! Protocolo {protocolo} para {paciente_clean} "
                    f"com {doc['medico']} ({doc['especialidade']}) em {data_hora_clean} ({matched_convenio})."
                ),
            }

    def cancelar_consulta(self, protocolo: str) -> bool:
        """Cancela a consulta pelo protocolo e devolve o horário para a agenda do médico."""
        proto_clean = protocolo.strip().upper()
        if not proto_clean:
            return False

        with self._lock:
            for ag in self._data["agendamentos"]:
                if ag["protocolo"].upper() == proto_clean and ag["status"] == "confirmado":
                    ag["status"] = "cancelado"
                    doc = self._find_doctor(ag["medico"])
                    if doc is not None and ag["data_hora"] not in doc["horarios_disponiveis"]:
                        doc["horarios_disponiveis"].append(ag["data_hora"])
                        doc["horarios_disponiveis"].sort()
                    self._save()
                    return True
            return False

    def consultar_agendamento(self, protocolo: str) -> dict[str, Any]:
        """Busca os dados de um agendamento específico pelo código de protocolo."""
        proto_clean = protocolo.strip().upper()
        with self._lock:
            for ag in self._data["agendamentos"]:
                if ag["protocolo"].upper() == proto_clean:
                    return {"encontrado": True, **copy.deepcopy(ag)}
            return {
                "encontrado": False,
                "erro": f"Nenhum agendamento encontrado para o protocolo '{protocolo}'.",
            }

    def listar_especialidades_e_convenios(self) -> dict[str, Any]:
        """Lista todas as especialidades e convênios atendidos na clínica."""
        with self._lock:
            especialidades = sorted({doc["especialidade"] for doc in self._data["especialistas"]})
            convenios = sorted(
                {conv for doc in self._data["especialistas"] for conv in doc["convenios"]}
            )
            return {
                "especialidades": especialidades,
                "convenios": convenios,
            }


_default_store = ClinicStore()


def get_store() -> ClinicStore:
    """Retorna a instância global padrão da agenda da clínica."""
    return _default_store
