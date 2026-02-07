from googlesearch import search

def run_dork_query(query):
    """Runs a Google dork query and returns the results."""
    results = []
    for result in search(query, num=10, stop=10, pause=2):
        results.append({
            'url': result.url,
            'title': result.title
        })
    return results
