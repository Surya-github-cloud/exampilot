"""Read-only Markdown view that never renders HTML or loads resources from model output."""
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QTextBrowser


class AnswerView(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)

    def loadResource(self, resource_type, url):
        return None

    def show_markdown(self, text: str):
        features = (QTextDocument.MarkdownFeature.MarkdownDialectGitHub
                    | QTextDocument.MarkdownFeature.MarkdownNoHTML)
        self.document().setMarkdown(text, features)
