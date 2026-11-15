const fs = require('fs');

async function test() {
  try {
    // 1. Fresh file upload with distinct content
    const baseContent = fs.readFileSync('data/sample/incident_assumptions.csv', 'utf8');
    const freshContent = baseContent + `\nSCN-TEST-FRESH-${Date.now()},0.15,500000,Automated integration verification assumption`;
    const freshBlob = new Blob([freshContent], { type: 'text/csv' });
    
    const freshFormData = new FormData();
    freshFormData.append('file', freshBlob, 'fresh_incident_assumptions.csv');
    freshFormData.append('dataset_type', 'incident_assumptions');
    freshFormData.append('source_name', 'Integration Test Suite');
    freshFormData.append('source_type', 'user_assumption');
    freshFormData.append('data_label', 'synthetic');
    freshFormData.append('allow_partial', 'false');

    const resFresh = await fetch('http://localhost:8000/api/data/upload', {
      method: 'POST',
      body: freshFormData
    });
    const jsonFresh = await resFresh.json();
    console.log('UPLOAD FRESH FILE RESULT:', jsonFresh.status, '| rows_received:', jsonFresh.rows_received, '| rows_accepted:', jsonFresh.rows_accepted, '| errors:', jsonFresh.total_errors);

    // 2. Exact Duplicate upload of the same fresh file
    const resDup = await fetch('http://localhost:8000/api/data/upload', {
      method: 'POST',
      body: freshFormData
    });
    const jsonDup = await resDup.json();
    console.log('UPLOAD DUPLICATE RESULT:', jsonDup.status, '| message:', jsonDup.message || 'Duplicate detected');

    // 3. Bad file upload (missing column)
    const badFormData = new FormData();
    const badContent = fs.readFileSync('backend/tests/fixtures/missing_column.csv');
    const badBlob = new Blob([badContent], { type: 'text/csv' });
    badFormData.append('file', badBlob, 'missing_column.csv');
    badFormData.append('dataset_type', 'assets');
    badFormData.append('source_name', 'Bad Upload Test');
    badFormData.append('source_type', 'asset_inventory');
    badFormData.append('data_label', 'synthetic');

    const resBad = await fetch('http://localhost:8000/api/data/upload', {
      method: 'POST',
      body: badFormData
    });
    const jsonBad = await resBad.json();
    console.log('UPLOAD BAD FILE RESULT:', jsonBad.status, '| total_errors:', jsonBad.total_errors, '| error code:', jsonBad.errors?.[0]?.code, '| message:', jsonBad.errors?.[0]?.message);
  } catch (err) {
    console.error('Test error:', err);
  }
}

test();
