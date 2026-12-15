/*
 * Copyright 2019 - 2021 VMware, Inc.
 */

import React, {useState} from 'react';

async function callBackend(path, method = 'POST', body) {
    const response = await fetch(path, {
        method,
        headers: body ? {'Content-Type': 'application/json'} : undefined,
        body: body ? JSON.stringify(body) : undefined,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.error) {
        throw new Error(data.error || `HTTP ${response.status}`);
    }
    return data;
}

const ImageSearchForm = ({setSearchResults, onClearResults, onSearch}) => {
    const [searchQuery, setSearchQuery] = useState('');
    const [busy, setBusy] = useState(false);
    const [status, setStatus] = useState(null);

    const run = async (label, action) => {
        setBusy(true);
        setStatus({kind: 'info', text: `${label}...`});
        try {
            const message = await action();
            setStatus(message ? {kind: 'success', text: message} : null);
        } catch (error) {
            setStatus({kind: 'error', text: `${label} failed: ${error.message}`});
        } finally {
            setBusy(false);
        }
    };

    const handleSearch = (event) => {
        event.preventDefault();
        const query = searchQuery.trim();
        if (!query || busy) {
            return;
        }
        onClearResults();
        run('Searching', async () => {
            const results = await callBackend('/searchImages', 'POST', {searchQuery: query});
            setSearchResults(results);
            onSearch(query);
            setSearchQuery('');
            return results.length === 0 ? 'No images matched. Try a different description.' : null;
        });
    };

    const loadEmbeddings = () => run('Loading embeddings (the first run downloads the dataset)',
        async () => (await callBackend('/loadEmbeddings')).message);

    const createIndex = () => run('Creating index',
        async () => (await callBackend('/createIndex')).message);

    const deleteIndex = () => run('Deleting index',
        async () => (await callBackend('/deleteIndex', 'DELETE')).message);

    return (
        <>
            <form className="ImagesForm" onSubmit={handleSearch}>
                <input
                    className="ImagesForm__image-input"
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Enter your search"
                />
                <button disabled={busy} type="submit">
                    Search Images
                </button>
                <button disabled={busy} type="button" onClick={loadEmbeddings}>
                    Load Embeddings
                </button>
                <button disabled={busy} type="button" onClick={createIndex}>
                    Create Index
                </button>
                <button disabled={busy} type="button" onClick={deleteIndex}>
                    Delete Index and Data
                </button>
            </form>
            {status && <p className={`status status--${status.kind}`} role="status">{status.text}</p>}
        </>
    );
};

export default ImageSearchForm;
