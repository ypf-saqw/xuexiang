import os
import uuid
import logging
import win32com.client  # 调用Office COM接口（旧版格式转换）
from io import BytesIO
from fastapi import UploadFile
from PIL import Image, ImageDraw, ImageFont
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from sqlalchemy.orm import Session
from config import FILE_UPLOAD_PATH  # 移除 FILE_ACCESS_URL 导入

# 开启日志（方便排查水印失败原因）
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ===================== 通用工具函数 =====================
def get_available_font():
    """获取系统可用中文字体（解决水印字体乱码）"""
    font_paths = [
        # Windows系统
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/msyh.ttc",  # 微软雅黑
        # Mac系统
        "/System/Library/Fonts/PingFang.ttc",  # 苹方
        # Linux系统
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",  # 文泉驿微米黑
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for path in font_paths:
        if os.path.exists(path):
            logger.info(f"使用字体：{path}")
            return ImageFont.truetype(path, 36)
    # 兜底用默认字体（可能显示方块）
    logger.warning("未找到中文字体，使用默认字体")
    return ImageFont.load_default(size=36)


# ===================== 旧版格式转换函数（支持doc/xls/ppt转新版） =====================
def convert_doc_to_docx(old_path: str, new_path: str):
    """doc（旧版Word）转docx（新版Word）"""
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False  # 后台运行，不显示Word窗口
        word.DisplayAlerts = 0  # 关闭弹窗提示
        doc = word.Documents.Open(old_path)
        doc.SaveAs(new_path, FileFormat=12)  # 12 = docx格式
        doc.Close()
        word.Quit()
        logger.info(f"doc转docx成功：{old_path} → {new_path}")
        return True
    except Exception as e:
        logger.error(f"doc转docx失败：{str(e)}")
        return False


def convert_xls_to_xlsx(old_path: str, new_path: str):
    """xls（旧版Excel）转xlsx（新版Excel）"""
    try:
        excel = win32com.client.Dispatch("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = 0
        wb = excel.Workbooks.Open(old_path)
        wb.SaveAs(new_path, FileFormat=51)  # 51 = xlsx格式
        wb.Close()
        excel.Quit()
        logger.info(f"xls转xlsx成功：{old_path} → {new_path}")
        return True
    except Exception as e:
        logger.error(f"xls转xlsx失败：{str(e)}")
        return False


def convert_ppt_to_pptx(old_path: str, new_path: str):
    """ppt（旧版PPT）转pptx（新版PPT）"""
    try:
        # 兼容不同Office版本的ProgID
        try:
            ppt = win32com.client.Dispatch("PowerPoint.Application")
        except:
            ppt = win32com.client.Dispatch("PowerPoint.Application.16")  # Office2016+
        ppt.Visible = False
        ppt.DisplayAlerts = 0
        prs = ppt.Presentations.Open(old_path, ReadOnly=True)  # 只读打开，避免占用
        prs.SaveAs(new_path, FileFormat=24)  # 24 = pptx格式
        prs.Close()
        ppt.Quit()
        logger.info(f"ppt转pptx成功：{old_path} → {new_path}")
        return True
    except Exception as e:
        logger.error(f"ppt转pptx失败：{str(e)}")
        return False


def convert_new_to_old(new_path: str, old_path: str, old_suffix: str):
    """新版格式转回旧版（可选，水印后还原为原格式）"""
    try:
        if old_suffix == ".doc":
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            doc = word.Documents.Open(new_path)
            doc.SaveAs(old_path, FileFormat=0)  # 0 = doc格式
            doc.Close()
            word.Quit()
        elif old_suffix == ".xls":
            excel = win32com.client.Dispatch("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = 0
            wb = excel.Workbooks.Open(new_path)
            wb.SaveAs(old_path, FileFormat=56)  # 56 = xls格式
            wb.Close()
            excel.Quit()
        elif old_suffix == ".ppt":
            ppt = win32com.client.Dispatch("PowerPoint.Application")
            ppt.Visible = False
            ppt.DisplayAlerts = 0
            prs = ppt.Presentations.Open(new_path)
            prs.SaveAs(old_path, FileFormat=1)  # 1 = ppt格式
            prs.Close()
            ppt.Quit()
        logger.info(f"转回旧版格式成功：{new_path} → {old_path}")
        # 删除临时新版文件
        if os.path.exists(new_path):
            os.remove(new_path)
        return True
    except Exception as e:
        logger.error(f"转回旧版格式失败：{str(e)}")
        return False


# ===================== 各格式水印核心函数 =====================
def add_image_watermark(input_path: str, output_path: str, watermark_text: str):
    """图片水印（jpg/jpeg/png/bmp）"""
    try:
        img = Image.open(input_path)
        # 处理透明通道
        if img.mode == 'RGBA':
            img = img.convert('RGB')

        draw = ImageDraw.Draw(img)
        width, height = img.size
        font = get_available_font()

        # 计算水印位置（居中）
        text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        position = (width // 2 - text_width // 2, height // 2 - text_height // 2)

        # 绘制半透明水印
        if img.mode == 'RGB':
            img = img.convert('RGBA')
            draw = ImageDraw.Draw(img)
            draw.text(position, watermark_text, font=font, fill=(128, 128, 128, 128))  # 灰色半透明
            img = img.convert('RGB')  # 转回RGB保存
        else:
            draw.text(position, watermark_text, font=font, fill=(128, 128, 128))

        img.save(output_path)
        logger.info(f"图片水印添加成功：{output_path}")
    except Exception as e:
        logger.error(f"图片水印添加失败：{str(e)}")
        raise Exception(f"图片水印处理失败：{str(e)}")


def add_pdf_watermark(input_path: str, output_path: str, watermark_text: str):
    """PDF水印"""
    try:
        reader = PdfReader(input_path)
        writer = PdfWriter()

        # 创建水印PDF（带旋转+半透明）
        watermark_buffer = BytesIO()
        c = canvas.Canvas(watermark_buffer, pagesize=A4)
        # 解决PDF中文显示问题
        try:
            c.setFont("STSong-Light", 36)  # 中文字体
        except:
            logger.warning("PDF中文字体缺失，使用默认字体")
            c.setFont("Helvetica", 36)
        c.setFillColorRGB(0.5, 0.5, 0.5, 0.5)  # 灰色半透明
        c.rotate(45)  # 旋转45度
        c.drawString(200, 200, watermark_text)  # 水印位置
        c.save()
        watermark_buffer.seek(0)

        watermark_pdf = PdfReader(watermark_buffer)
        watermark_page = watermark_pdf.pages[0]

        # 为每一页添加水印
        for page in reader.pages:
            page.merge_page(watermark_page)
            writer.add_page(page)

        # 保存水印后的PDF
        with open(output_path, "wb") as f:
            writer.write(f)
        logger.info(f"PDF水印添加成功：{output_path}")
    except Exception as e:
        logger.error(f"PDF水印添加失败：{str(e)}")
        raise Exception(f"PDF水印处理失败：{str(e)}")


def add_word_watermark(input_path: str, output_path: str, watermark_text: str):
    """Word水印（docx）"""
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Pt, RGBColor
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls

        doc = Document(input_path)
        # 给所有节的页眉添加水印（Word水印核心逻辑）
        for section in doc.sections:
            header = section.header
            para = header.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER  # 居中

            # 设置水印文本样式
            run = para.add_run(watermark_text)
            run.font.size = Pt(50)  # 字体大小
            run.font.color.rgb = RGBColor(128, 128, 128)  # 灰色
            run.font.name = "黑体"  # 中文字体

            # 旋转水印45度
            rot = parse_xml(f'<w:rot {nsdecls("w")} w:val="45"/>')
            para._p.get_or_add_pPr().append(rot)

        doc.save(output_path)
        logger.info(f"Word水印添加成功：{output_path}")
    except Exception as e:
        logger.error(f"Word水印添加失败：{str(e)}")
        raise Exception(f"Word水印处理失败：{str(e)}")


def add_excel_watermark(input_path: str, output_path: str, watermark_text: str):
    """Excel水印（xlsx）"""
    try:
        from openpyxl import load_workbook
        from openpyxl.drawing.text import Paragraph, ParagraphProperties, CharacterProperties
        from openpyxl.drawing.shapes import ShapeStyle, TextBody
        from openpyxl.drawing.xdr import XDRPoint2D, XDRPositiveSize2D
        from openpyxl.drawing.spreadsheet_drawing import OneCellAnchor, Shape as XLSShape

        wb = load_workbook(input_path)
        # 给每个工作表添加水印
        for sheet in wb.worksheets:
            # 创建水印文本样式
            cp = CharacterProperties(sz=3600, solidFill="808080")  # 36号字+灰色
            pp = ParagraphProperties(algn="ctr")  # 居中
            para = Paragraph(pPr=pp, rPr=cp, text=watermark_text)
            text_body = TextBody(pr=None, bodyPr=None, p=[para])

            # 创建覆盖整个表格的形状
            shape = XLSShape(
                type="rect",
                textBody=text_body,
                style=ShapeStyle(fill=None, outline=None),  # 无背景/边框
                xdrBounds=XDRPositiveSize2D(width=1000000, height=1000000)  # 全屏覆盖
            )
            shape.rot = 45  # 旋转45度
            anchor = OneCellAnchor(
                from_=XDRPoint2D(x=0, y=0),
                ext=XDRPositiveSize2D(width=0, height=0),
                shape=shape
            )
            # 确保工作表有绘图对象
            if not hasattr(sheet, '_drawing'):
                sheet._drawing = sheet._new_drawing()
            sheet._drawing.add_drawing(anchor)

        wb.save(output_path)
        logger.info(f"Excel水印添加成功：{output_path}")
    except Exception as e:
        logger.error(f"Excel水印添加失败：{str(e)}")
        raise Exception(f"Excel水印处理失败：{str(e)}")


def add_ppt_watermark(input_path: str, output_path: str, watermark_text: str):
    """PPT水印（pptx）- 增强版：直接给每个幻灯片加水印（绕过母版兼容问题）"""
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt, Cm
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
        from pptx.enum.shapes import MSO_SHAPE

        prs = Presentation(input_path)
        # 遍历所有幻灯片，逐个添加水印（不依赖母版）
        for slide in prs.slides:
            # 1. 创建全屏半透明背景（防止水印被遮挡）
            rect = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                Inches(0), Inches(0),  # 左上角坐标（全屏起点）
                prs.slide_width, prs.slide_height  # 宽高=幻灯片尺寸
            )
            rect.fill.solid()
            rect.fill.fore_color.rgb = RGBColor(240, 240, 240)  # 浅灰色
            rect.fill.transparency = 0.95  # 几乎透明
            rect.line.fill.background()  # 去掉边框
            # 把矩形放到最底层
            slide.shapes._spTree.remove(rect._element)
            slide.shapes._spTree.insert(0, rect._element)

            # 2. 添加水印文本框（居中+旋转）
            txBox = slide.shapes.add_textbox(
                prs.slide_width / 2 - Cm(7.5),  # 水平居中
                prs.slide_height / 2 - Cm(2.5),  # 垂直居中
                Cm(15), Cm(5)  # 文本框大小
            )
            tf = txBox.text_frame
            tf.text = watermark_text

            # 设置文本样式
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.font.size = Pt(48)  # 大号字体，确保可见
            p.font.color.rgb = RGBColor(128, 128, 128)  # 灰色
            p.font.name = "黑体"
            p.font.bold = True

            # 旋转文本框+透明处理
            txBox.rotation = 30  # 旋转30度（更易识别）
            txBox.fill.solid()
            txBox.fill.fore_color.rgb = RGBColor(255, 255, 255)
            txBox.fill.transparency = 1.0  # 文本框背景全透明
            txBox.line.fill.background()  # 去掉边框

            # 把水印放到顶层（但在内容下方）
            slide.shapes._spTree.remove(txBox._element)
            slide.shapes._spTree.insert(1, txBox._element)

        # 保存水印后的PPT
        prs.save(output_path)
        logger.info(f"PPT水印添加成功（逐页添加）：{output_path}")
    except Exception as e:
        logger.error(f"PPT水印添加失败：{str(e)}")
        # 打印详细错误栈，方便排查
        import traceback
        logger.error(traceback.format_exc())
        raise Exception(f"PPT水印处理失败：{str(e)}")


# ===================== 新增：重新加水印函数 =====================
def rewatermark_exist_file(file_path: str, suffix: str, watermark_text: str) -> bool:
    """
    对已上传的文件重新加水印
    :param file_path: 文件本地路径
    :param suffix: 文件后缀（如.docx/.pdf）
    :param watermark_text: 水印文本
    :return: 是否成功
    """
    try:
        temp_new_path = None
        # 旧版格式（doc/xls/ppt）：先转新版→加水印→转回旧版
        if suffix == ".doc":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.docx")
            if not convert_doc_to_docx(file_path, temp_new_path):
                raise Exception("doc转docx失败")
            add_word_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, file_path, ".doc")

        elif suffix == ".xls":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.xlsx")
            if not convert_xls_to_xlsx(file_path, temp_new_path):
                raise Exception("xls转xlsx失败")
            add_excel_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, file_path, ".xls")

        elif suffix == ".ppt":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.pptx")
            if not convert_ppt_to_pptx(file_path, temp_new_path):
                raise Exception("ppt转pptx失败")
            add_ppt_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, file_path, ".ppt")

        # 新版格式直接加水印
        elif suffix in [".jpg", ".jpeg", ".png", ".bmp"]:
            add_image_watermark(file_path, file_path, watermark_text)

        elif suffix == ".pdf":
            add_pdf_watermark(file_path, file_path, watermark_text)

        elif suffix == ".docx":
            add_word_watermark(file_path, file_path, watermark_text)

        elif suffix == ".xlsx":
            add_excel_watermark(file_path, file_path, watermark_text)

        elif suffix == ".pptx":
            add_ppt_watermark(file_path, file_path, watermark_text)

        else:
            logger.warning(f"不支持的水印文件类型：{suffix}")
            return False

        # 清理临时文件
        if temp_new_path and os.path.exists(temp_new_path):
            os.remove(temp_new_path)
        logger.info(f"文件重新加水印成功：{file_path}")
        return True
    except Exception as e:
        logger.error(f"文件重新加水印失败：{str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


# ===================== 核心上传函数（整合所有格式水印） =====================
def upload_file_to_local(file: UploadFile, is_watermark: int, user_id: int, db: Session) -> str:
    """
    上传文件到本地，按需添加水印
    :param file: 上传的文件对象
    :param is_watermark: 是否加水印（1=是，0=否）
    :param user_id: 上传者ID（用于获取用户名作为水印）
    :param db: 数据库会话
    :return: 文件本地绝对路径（替代原HTTP URL）
    """
    # 生成唯一文件名（避免重复）
    suffix = os.path.splitext(file.filename)[-1].lower()
    file_name = f"{uuid.uuid4()}{suffix}"
    local_file_path = os.path.join(FILE_UPLOAD_PATH, file_name)  # 本地绝对路径

    # 保存原始文件到本地
    with open(local_file_path, "wb") as f:
        f.write(file.file.read())
    logger.info(f"原始文件保存成功：{local_file_path}")

    # 未选择加水印，直接返回本地路径
    if is_watermark != 1:
        logger.info("未选择添加水印，返回本地文件路径")
        return local_file_path

    # 获取水印文本（上传者用户名）
    from models import User
    user = db.query(User).filter(User.id == user_id).first()
    watermark_text = f"上传者：{user.username}" if user else "学享系统-匿名用户"
    logger.info(f"水印文本：{watermark_text}")

    # 处理旧版格式+加水印
    temp_new_path = None
    try:
        # 1. 旧版格式（doc/xls/ppt）：先转新版→加水印→转回旧版
        if suffix == ".doc":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.docx")
            if not convert_doc_to_docx(local_file_path, temp_new_path):
                raise Exception("doc转docx失败")
            add_word_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, local_file_path, ".doc")

        elif suffix == ".xls":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.xlsx")
            if not convert_xls_to_xlsx(local_file_path, temp_new_path):
                raise Exception("xls转xlsx失败")
            add_excel_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, local_file_path, ".xls")

        elif suffix == ".ppt":
            temp_new_path = os.path.join(FILE_UPLOAD_PATH, f"{uuid.uuid4()}.pptx")
            if not convert_ppt_to_pptx(local_file_path, temp_new_path):
                raise Exception("ppt转pptx失败")
            add_ppt_watermark(temp_new_path, temp_new_path, watermark_text)
            convert_new_to_old(temp_new_path, local_file_path, ".ppt")

        # 2. 新版格式直接加水印
        elif suffix in [".jpg", ".jpeg", ".png", ".bmp"]:
            add_image_watermark(local_file_path, local_file_path, watermark_text)

        elif suffix == ".pdf":
            add_pdf_watermark(local_file_path, local_file_path, watermark_text)

        elif suffix == ".docx":
            add_word_watermark(local_file_path, local_file_path, watermark_text)

        elif suffix == ".xlsx":
            add_excel_watermark(local_file_path, local_file_path, watermark_text)

        elif suffix == ".pptx":
            add_ppt_watermark(local_file_path, local_file_path, watermark_text)

        # 3. 不支持的格式
        else:
            logger.warning(f"不支持的水印文件类型：{suffix}，返回原始文件路径")
            return local_file_path

    except Exception as e:
        logger.error(f"水印处理失败（含旧版转换）：{str(e)}")
        # 清理临时文件
        if temp_new_path and os.path.exists(temp_new_path):
            os.remove(temp_new_path)
        # 水印失败仍返回原始文件本地路径
        return local_file_path

    # 水印处理成功，返回本地绝对路径
    logger.info(f"水印处理完成，返回本地路径：{local_file_path}")
    return local_file_path


# ===================== 删除文件函数 =====================
def delete_local_file(file_path: str) -> None:
    """根据文件本地路径/URL删除本地文件（兼容两种格式）"""
    # 兼容：如果传入的是URL，提取文件名；如果是本地路径，直接使用
    if file_path.startswith("http"):
        file_name = file_path.split("/")[-1]
        local_file_path = os.path.join(FILE_UPLOAD_PATH, file_name)
    else:
        local_file_path = file_path

    if os.path.exists(local_file_path):
        os.remove(local_file_path)
        logger.info(f"文件已删除：{local_file_path}")
    else:
        logger.warning(f"文件不存在，无需删除：{local_file_path}")