import { useCallback, useEffect, useState } from 'react';
import {
  Alert, Badge, Box, Button, Card, FileInput, Group, Loader, NumberInput, Stack, Switch, Text,
  TextInput, Textarea, Title, Tooltip, ActionIcon, Collapse,
} from '@mantine/core';
import { IconTrash, IconUpload, IconLink, IconSearch } from '@tabler/icons-react';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';

async function api(path, options) {
  const res = await fetch(`${API}/research${path}`, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Erreur ${res.status}`);
  return body;
}

const STATUS_STYLE = {
  supported: { background: 'rgba(47,158,68,0.14)', label: 'Soutenue par les passages' },
  supported_uncited: { background: 'rgba(240,140,0,0.14)', label: 'Retrouvée dans les passages, mais sans citation' },
  unsupported: { background: 'rgba(224,49,49,0.18)', label: 'Non soutenue par les passages' },
  uncheckable: { background: 'transparent', label: 'Trop courte pour être vérifiée' },
  abstention: { background: 'transparent', label: 'Pas de réponse dans les documents' },
};

function Sentence({ s }) {
  const style = STATUS_STYLE[s.status] || STATUS_STYLE.uncheckable;
  const detail = [style.label, s.reason, s.coverage != null ? `couverture ${Math.round(s.coverage * 100)} %` : null]
    .filter(Boolean).join(' - ');
  return (
    <Tooltip label={detail} multiline w={320} withArrow>
      <span style={{
        background: style.background,
        borderBottom: s.status === 'unsupported' ? '2px solid #e03131' : 'none',
        padding: '1px 2px', borderRadius: 3, marginRight: 4,
      }}>{s.text}</span>
    </Tooltip>
  );
}

export default function Research() {
  const [config, setConfig] = useState(null);
  const [docs, setDocs] = useState([]);
  const [file, setFile] = useState(null);
  const [url, setUrl] = useState('');
  const [question, setQuestion] = useState('');
  const [topK, setTopK] = useState(5);
  const [rerank, setRerank] = useState(true);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showPassages, setShowPassages] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [c, d] = await Promise.all([api('/config'), api('/documents')]);
      setConfig(c);
      setDocs(d.documents);
    } catch (e) {
      setError(`API injoignable (${API}) : ${e.message}`);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const run = async (fn) => {
    setBusy(true);
    setError('');
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const upload = () => run(async () => {
    const form = new FormData();
    form.append('file', file);
    await api('/documents', { method: 'POST', body: form });
    setFile(null);
    await refresh();
  });

  const addUrl = () => run(async () => {
    await api('/documents/url', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }),
    });
    setUrl('');
    await refresh();
  });

  const remove = (id) => run(async () => {
    await api(`/documents/${id}`, { method: 'DELETE' });
    await refresh();
  });

  const ask = () => run(async () => {
    setResult(null);
    setResult(await api('/ask', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, top_k: topK, rerank }),
    }));
  });

  const v = result?.verification;

  return (
    <Stack p="md" gap="md" maw={980} mx="auto">
      <div>
        <Title order={2}>Recherche dans vos documents</Title>
        <Text c="dimmed" size="sm">
          Les réponses citent leurs sources, et chaque phrase est comparée aux passages retrouvés.
          {config && ` Générateur : ${config.provider} - embeddings : ${config.embedder}.`}
        </Text>
      </div>

      {error && <Alert color="red" withCloseButton onClose={() => setError('')}>{error}</Alert>}

      <Card withBorder>
        <Title order={4} mb="xs">Documents ({docs.length})</Title>
        <Group align="flex-end" mb="xs">
          <FileInput placeholder="PDF, Markdown, texte, HTML" accept=".pdf,.md,.markdown,.txt,.html,.htm"
            value={file} onChange={setFile} style={{ flex: 1, minWidth: 220 }} />
          <Button leftSection={<IconUpload size={16} />} onClick={upload} disabled={!file || busy}>Ajouter</Button>
        </Group>
        <Group align="flex-end" mb="sm">
          <TextInput placeholder="https://..." value={url} onChange={(e) => setUrl(e.currentTarget.value)}
            style={{ flex: 1, minWidth: 220 }} />
          <Button variant="light" leftSection={<IconLink size={16} />} onClick={addUrl} disabled={!url || busy}>
            Ajouter une page web
          </Button>
        </Group>
        {docs.length === 0 && <Text size="sm" c="dimmed">Aucun document pour l'instant.</Text>}
        {docs.map((d) => (
          <Group key={d.id} justify="space-between" py={4}>
            <Text size="sm">{d.name} <Text span c="dimmed" size="xs">- {d.chunks} passages</Text></Text>
            <ActionIcon variant="subtle" color="red" aria-label={`Supprimer ${d.name}`} onClick={() => remove(d.id)}>
              <IconTrash size={16} />
            </ActionIcon>
          </Group>
        ))}
      </Card>

      <Card withBorder>
        <Textarea label="Question" autosize minRows={2} value={question}
          onChange={(e) => setQuestion(e.currentTarget.value)} />
        <Group mt="sm" align="flex-end">
          <NumberInput label="Passages" min={1} max={10} value={topK} onChange={setTopK} w={100} />
          <Switch label="Reranking" checked={rerank} onChange={(e) => setRerank(e.currentTarget.checked)} />
          <Button leftSection={busy ? <Loader size={14} color="white" /> : <IconSearch size={16} />}
            onClick={ask} disabled={question.trim().length < 3 || docs.length === 0 || busy} ml="auto">
            Répondre
          </Button>
        </Group>
      </Card>

      {result && (
        <Card withBorder>
          <Group mb="xs" gap="xs">
            <Title order={4}>Réponse</Title>
            {v.abstained
              ? <Badge color="gray">pas de réponse dans les documents</Badge>
              : v.all_supported
                ? <Badge color="green">toutes les phrases sont soutenues</Badge>
                : <Badge color="red">{v.unsupported} phrase(s) non soutenue(s)</Badge>}
          </Group>
          <Text style={{ lineHeight: 1.7 }}>
            {result.sentences.map((s, i) => <Sentence key={i} s={s} />)}
          </Text>
          <Text size="xs" c="dimmed" mt="xs">
            Le contrôle est lexical : il repère les ajouts, les chiffres inventés et les citations erronées,
            pas tous les contresens.
          </Text>

          {result.citations.length > 0 && (
            <Box mt="md">
              <Title order={5} mb={4}>Sources citées</Title>
              {result.citations.map((c, i) => (
                <Box key={i} mb="xs" pl="sm" style={{ borderLeft: '3px solid #339af0' }}>
                  <Text size="sm" fw={600}>[{c.n}] {c.file}{c.page ? `, p. ${c.page}` : ''}{c.heading ? ` - ${c.heading}` : ''}</Text>
                  <Text size="sm" fs="italic">« {c.quote} »</Text>
                </Box>
              ))}
            </Box>
          )}

          <Button variant="subtle" size="xs" mt="sm" onClick={() => setShowPassages((x) => !x)}>
            {showPassages ? 'Masquer' : 'Voir'} les {result.passages.length} passages retrouvés
          </Button>
          <Collapse in={showPassages}>
            {result.passages.map((p) => (
              <Box key={p.n} mt="xs" p="xs" style={{ background: 'rgba(128,128,128,0.08)', borderRadius: 6 }}>
                <Text size="xs" c="dimmed">[{p.n}] {p.file}{p.page ? `, p. ${p.page}` : ''} - score {p.score}</Text>
                <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>{p.text}</Text>
              </Box>
            ))}
          </Collapse>
        </Card>
      )}
    </Stack>
  );
}
