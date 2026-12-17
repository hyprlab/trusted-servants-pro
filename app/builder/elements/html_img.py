"""HTML IMG: Breakdance's HTML IMG, a bare <img> whose attributes are set
one by one (each can take dynamic data)."""

ELEMENT = {
    "type": "html_img",
    "v": 2,
    "label": "HTML IMG",
    "category": "advanced",
    "icon": "file-image",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "attributes": {
                            "src": "/media/a.jpg",
                            "srcset": "/media/a-480.jpg 480w, /media/a.jpg 1200w",
                            "sizes": "(max-width: 600px) 480px, 1200px",
                            "alt": 'A "quoted" view',
                            "loading": "lazy",
                            "width": "1200",
                            "height": "800",
                        }
                    }
                }
            }
        },
    ],
}
