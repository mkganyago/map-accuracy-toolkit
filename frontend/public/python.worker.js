/* Scientific computations stay in this worker; no uploaded data leave the device. */
const runtimeURL = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
let runtime;
function status(message) { self.postMessage({ type: 'status', message }); }
async function initialize() {
  status('Downloading Python engine…');
  importScripts(runtimeURL + 'pyodide.js');
  const py = await loadPyodide({ indexURL: runtimeURL });
  status('Loading scientific libraries…');
  await py.loadPackage(['numpy', 'scipy', 'matplotlib', 'pydantic']);
  for (const module of ['engine', 'toc', 'assessment', 'resampling']) {
    const response = await fetch(new URL(`python/${module}.py`, self.location.href));
    if (!response.ok) throw new Error('Could not load the calculation engine. Reload to retry.');
    py.FS.writeFile(`/home/pyodide/${module}.py`, await response.text());
  }
  await py.runPythonAsync(`
import os
os.environ['MPLBACKEND'] = 'Agg'
import json, base64
import engine, toc, assessment

def dispatch(path, payload):
    models = {'compute': engine.Data, 'plot': engine.Plot, 'import': engine.Import,
              'plan': engine.Plan, 'compare': engine.Records, 'toc-inspect': toc.CSVInput, 'toc': toc.TOCInput, 'toc-plot': toc.TOCPlot, 'record-compute': assessment.RecordInput, 'record-plot': assessment.RecordPlot, 'descriptive-plot': engine.Plot}
    functions = {'compute': engine.compute, 'plot': engine.plot, 'import': engine.load,
                 'plan': engine.plan, 'compare': engine.compare, 'toc-inspect': toc.inspect_csv, 'toc': toc.compute_toc, 'toc-plot': toc.plot_toc, 'record-compute': assessment.compute, 'record-plot': assessment.plot, 'descriptive-plot': assessment.descriptive_plot}
    try:
        result = functions[path](models[path](**json.loads(payload)))
        if path in ('plot', 'toc-plot', 'record-plot', 'descriptive-plot'):
            result = {'image': base64.b64encode(result.body).decode('ascii'), 'mime': result.media_type}
        return json.dumps({'result': result}, allow_nan=False)
    except Exception as exc:
        return json.dumps({'error': str(getattr(exc, 'detail', exc))})
`);
  status('Python engine ready');
  return py;
}
// Serialize requests because the interpreter and plotting state are shared.
let queue = Promise.resolve();
self.onmessage = ({ data: { id, path, payload } }) => {
  queue = queue.then(async () => {
    try {
      if (!runtime) runtime = initialize().catch(error => { runtime = null; throw error; });
      const py = await runtime;
      py.globals.set('_request_path', path);
      py.globals.set('_request_payload', JSON.stringify(payload));
      const output = JSON.parse(await py.runPythonAsync('dispatch(_request_path, _request_payload)'));
      self.postMessage({ id, ...output });
    } catch (error) {
      self.postMessage({ id, error: 'Python engine could not start. Check your internet connection and retry. ' + error.message });
    }
  });
};
