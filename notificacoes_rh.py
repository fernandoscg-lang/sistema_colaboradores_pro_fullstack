"""Notificações de RH: extensão personalizada criada pelo proprietário do projeto."""

from datetime import date, timedelta

from flask import abort, jsonify, request


class NotificacoesRH:
    """Gera alertas internos para férias e treinamentos próximos."""

    JANELA_DIAS = 7

    def __init__(self, connect_db, current_user_id):
        self.connect_db = connect_db
        self.current_user_id = current_user_id
        self._ensure_schema()

    def _ensure_schema(self):
        with self.connect_db() as conn:
            conn.execute(
                '''
                CREATE TABLE IF NOT EXISTS notificacoes_rh_lidas (
                    usuario_id INTEGER NOT NULL,
                    evento_chave TEXT NOT NULL,
                    lida_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (usuario_id, evento_chave),
                    FOREIGN KEY(usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
                )
                '''
            )

    def register_routes(self, app, authenticated):
        app.add_url_rule(
            '/api/notificacoes',
            endpoint='listar_notificacoes_rh',
            view_func=authenticated(self.listar),
            methods=['GET'],
        )
        app.add_url_rule(
            '/api/notificacoes/lida',
            endpoint='marcar_notificacao_rh_lida',
            view_func=authenticated(self.marcar_lida),
            methods=['POST'],
        )

    def _eventos_proximos(self, hoje=None):
        hoje = hoje or date.today()
        limite = hoje + timedelta(days=self.JANELA_DIAS)
        inicio = hoje.isoformat()
        fim = limite.isoformat()
        with self.connect_db() as conn:
            ferias = conn.execute(
                '''
                SELECT fr.id, fr.inicio AS data, f.nome AS colaborador
                FROM ferias fr
                JOIN funcionarios f ON f.id = fr.funcionario_id
                WHERE fr.status = 'Pendente' AND fr.inicio BETWEEN ? AND ?
                ORDER BY fr.inicio, f.nome
                ''',
                (inicio, fim),
            ).fetchall()
            treinamentos = conn.execute(
                '''
                SELECT id, titulo, data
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
                'title': f'Férias de {row["colaborador"]}',
                'message': 'Início das férias previsto para',
                'date': row['data'],
            }
            for row in ferias
        ]
        eventos.extend(
            {
                'event_key': f'treinamento:{row["id"]}',
                'type': 'treinamento',
                'title': row['titulo'],
                'message': 'Treinamento agendado para',
                'date': row['data'],
            }
            for row in treinamentos
        )
        eventos.sort(key=lambda evento: (evento['date'], evento['type'], evento['title']))
        return eventos

    def listar(self):
        usuario_id = self.current_user_id()
        if not usuario_id:
            abort(401)
        eventos = self._eventos_proximos()
        with self.connect_db() as conn:
            lidas = {
                row['evento_chave']
                for row in conn.execute(
                    'SELECT evento_chave FROM notificacoes_rh_lidas WHERE usuario_id = ?',
                    (usuario_id,),
                ).fetchall()
            }
        nao_lidas = [evento for evento in eventos if evento['event_key'] not in lidas]
        return jsonify({'items': nao_lidas, 'unread_count': len(nao_lidas)})

    def marcar_lida(self):
        payload = request.get_json(silent=True) or {}
        evento_chave = str(payload.get('event_key', ''))
        eventos_validos = {evento['event_key'] for evento in self._eventos_proximos()}
        if evento_chave not in eventos_validos:
            abort(404, description='A notificação não está mais disponível.')

        usuario_id = self.current_user_id()
        if not usuario_id:
            abort(401)
        with self.connect_db() as conn:
            conn.execute(
                '''
                INSERT OR IGNORE INTO notificacoes_rh_lidas (usuario_id, evento_chave)
                VALUES (?, ?)
                ''',
                (usuario_id, evento_chave),
            )
        return jsonify({'ok': True})

