import { mountRetestButton } from './histor-retest.js';

// Formguide change 1049608 in the public HISTOR log.
const button = mountRetestButton(document.getElementById('formguide-retest'), {
  endpoint: 'https://formguide.dev/mcp',
  previousToolSetDigest: 'sha256-CsZp6zHnofJjN4YQSpYe259dpLLfpD+j4YG1v1mgGSE=',
  toolSetDigest: 'sha256-yHm6glfKR/gkONT2BLuv3flyIqnlJVEsPuxaCcQRuPY=',
  beforeAt: '2026-12-26T04:37:03Z',
  afterAt: '2026-12-26T11:07:49Z',
  tools: ['get_frontier'],
  baseUrl: window.location.origin,
});

button.classList.add('btn', 'btn-primary');
