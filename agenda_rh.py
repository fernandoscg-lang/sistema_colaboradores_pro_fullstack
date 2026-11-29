"""Agenda de RH: extensão personalizada criada pelo proprietário do projeto."""

import calendar
from datetime import date

from flask import abort, jsonify, request


class AgendaRH:
    """Consulta férias e treinamentos agendados para a tela de calendário."""

    def __init__(self, connect_db):
        self.connect_db = connect_db

    def register_routes(self, app, authenticated):
        app.add_url_rule(
            '/api/agenda',
            endpoint='agenda_rh_month',
            view_func=authenticated(self.listar_mes),
            methods=['GET'],
        )

    def listar_mes(self):
        mes = request.args.get('mes', date.today().strftime('%Y-%m'))
        try:
            primeiro_dia = date.fromisoformat(f'{mes}-01')
        except ValueError:
            abort(400, description='Informe o mês no formato AAAA-MM.')

        ultimo_numero = calendar.monthrange(primeiro_dia.year, primeiro_dia.month)[1]
        ultimo_dia = primeiro_dia.replace(day=ultimo_numero)
        inicio = primeiro_dia.isoformat()
        fim = ultimo_dia.isoformat()

        with self.connect_db() as conn:
            ferias = conn.execute(
                '''
                SELECT fr.id, fr.funcionario_id, f.nome AS colaborador,
                       fr.inicio, fr.fim, fr.status
                FROM ferias fr
                JOIN funcionarios f ON f.id = fr.funcionario_id
                WHERE fr.inicio <= ? AND fr.fim >= ?
                ORDER BY fr.inicio, f.nome
                ''',
                (fim, inicio),
            ).fetchall()
            treinamentos = conn.execute(
                '''
                SELECT id, titulo, categoria, modalidade, data
                FROM treinamentos
                WHERE data BETWEEN ? AND ?
                ORDER BY data, titulo
                ''',
                (inicio, fim),
            ).fetchall()

        eventos = [
            {
                'event_key': f'ferias:{row["id"]}',
                'type': 'ferias',
                'title': f'Férias · {row["colaborador"]}',
                'start': row['inicio'],
                'end': row['fim'],
                'status': row['status'],
                'employee_id': row['funcionario_id'],
            }
            for row in ferias
        ]
        eventos.extend(
            {
                'event_key': f'treinamento:{row["id"]}',
                'type': 'treinamento',
                'title': row['titulo'],
                'start': row['data'],
                'end': row['data'],
                'status': 'Agendado',
                'category': row['categoria'],
                'modality': row['modalidade'],
            }
            for row in treinamentos
        )
        eventos.sort(key=lambda evento: (evento['start'], evento['type'], evento['title']))
        return jsonify({'month': mes, 'events': eventos})
