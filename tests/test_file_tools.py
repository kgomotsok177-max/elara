"""Tests for file tools: ReadFileTool, WriteFileTool, ListDirectoryTool."""

import os
import pytest
from pathlib import Path

from elara.tools.file_tools import ListDirectoryTool, ReadFileTool, WriteFileTool


@pytest.fixture()
def tmp_dir(tmp_path: Path) -> Path:
    return tmp_path


# --------------------------------------------------------------------------- #
# ReadFileTool                                                                 #
# --------------------------------------------------------------------------- #

class TestReadFileTool:
    def test_read_existing_file(self, tmp_dir):
        p = tmp_dir / "hello.txt"
        p.write_text("hello world", encoding="utf-8")
        tool = ReadFileTool()
        result = tool.run(path=str(p))
        assert result.success
        assert result.output == "hello world"

    def test_read_missing_file(self, tmp_dir):
        tool = ReadFileTool()
        result = tool.run(path=str(tmp_dir / "nope.txt"))
        assert not result.success
        assert "not found" in result.error.lower()

    def test_name_and_description(self):
        tool = ReadFileTool()
        assert tool.name == "read_file"
        assert tool.description


# --------------------------------------------------------------------------- #
# WriteFileTool                                                                #
# --------------------------------------------------------------------------- #

class TestWriteFileTool:
    def test_write_new_file(self, tmp_dir):
        p = tmp_dir / "output.txt"
        tool = WriteFileTool()
        result = tool.run(path=str(p), content="test content")
        assert result.success
        assert p.read_text(encoding="utf-8") == "test content"

    def test_write_creates_parent_dirs(self, tmp_dir):
        p = tmp_dir / "deep" / "nested" / "file.txt"
        tool = WriteFileTool()
        result = tool.run(path=str(p), content="nested")
        assert result.success
        assert p.exists()

    def test_write_overwrites_existing(self, tmp_dir):
        p = tmp_dir / "overwrite.txt"
        p.write_text("old", encoding="utf-8")
        tool = WriteFileTool()
        tool.run(path=str(p), content="new")
        assert p.read_text(encoding="utf-8") == "new"

    def test_name(self):
        assert WriteFileTool().name == "write_file"


# --------------------------------------------------------------------------- #
# ListDirectoryTool                                                            #
# --------------------------------------------------------------------------- #

class TestListDirectoryTool:
    def test_list_directory(self, tmp_dir):
        (tmp_dir / "a.txt").write_text("")
        (tmp_dir / "b.txt").write_text("")
        tool = ListDirectoryTool()
        result = tool.run(path=str(tmp_dir))
        assert result.success
        assert "a.txt" in result.output
        assert "b.txt" in result.output

    def test_list_missing_directory(self):
        tool = ListDirectoryTool()
        result = tool.run(path="/nonexistent_dir_xyz_abc")
        assert not result.success

    def test_list_file_as_dir(self, tmp_dir):
        f = tmp_dir / "file.txt"
        f.write_text("")
        tool = ListDirectoryTool()
        result = tool.run(path=str(f))
        assert not result.success

    def test_name(self):
        assert ListDirectoryTool().name == "list_directory"
