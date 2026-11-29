import os
import re
import shutil

import pandas as pd
import pytest
from reportlab.lib.units import cm

from pypdf import PdfReader

import nenga_csv_to_pdf as target


def layout_annotations(path):
    """各ページのレイアウト用注釈（Stamp）の一覧"""
    result = []
    for page in PdfReader(path).pages:
        annots = [a.get_object() for a in page.get('/Annots', [])]
        result.append([a for a in annots if a['/Subtype'] == '/Stamp'])
    return result


def has_layout_image(path) -> bool:
    """ページの本文にレイアウト画像が描かれているか"""
    for page in PdfReader(path).pages:
        xobjects = page['/Resources'].get('/XObject', {})
        if any(x.get_object()['/Subtype'] == '/Image' for x in xobjects.values()):
            return True
    return False


def count_pdf_pages(path) -> int:
    with open(path, 'rb') as f:
        return len(re.findall(rb'/Type /Page[^s]', f.read()))


class TestNormalizeZipcode:
    """郵便番号の整形"""

    @pytest.mark.parametrize(
        'zipcode',
        ['191-0053', '1-910053', '1910053-', '1910053', ' 191-0053 ',
         '１９１－００５３']
    )
    def test_数字以外を除いて半角数字にする(self, zipcode):
        assert target.normalize_zipcode(zipcode) == '1910053'

    def test_先頭の0を残す(self):
        assert target.normalize_zipcode('012-3456') == '0123456'

    @pytest.mark.parametrize('zipcode', ['', '   ', '-'])
    def test_数字が無いときは空文字(self, zipcode):
        assert target.normalize_zipcode(zipcode) == ''


class TestEditAddress:
    """住所の改行"""

    def test_16文字以内なら1行(self):
        assert target.edit_address(['東京都', '台東区', '1-1']) == ['東京都台東区1-1']

    def test_16文字を超える要素の前で改行する(self):
        result = target.edit_address(
            ['大阪府', '大阪市', 'なんとか町一丁目100-1-123', 'ENGLISH建物名'])
        assert result == ['大阪府大阪市', 'なんとか町一丁目100-1-123', 'ENGLISH建物名']

    def test_先頭の要素が16文字を超えても空行を作らない(self):
        assert target.edit_address(['あ' * 20, '建物']) == ['あ' * 20, '建物']

    def test_要素の途中では改行しない(self):
        result = target.edit_address(['東京都', 'い' * 17, '建物'])
        assert result == ['東京都', 'い' * 17, '建物']

    def test_空の要素は無視する(self):
        assert target.edit_address(['東京都', '', '  ', '千代田区']) == ['東京都千代田区']

    def test_すべて空なら空リスト(self):
        assert target.edit_address(['', '', '', '']) == []


class TestChineseNumeral:
    """漢数字への変換"""

    def test_半角数字(self):
        assert target.chinese_numeral('0123456789') == '〇一二三四五六七八九'

    def test_全角数字(self):
        assert target.chinese_numeral('０１２３４５６７８９') == '〇一二三四五六七八九'

    def test_ハイフン(self):
        assert target.chinese_numeral('1-2－3') == '一|二|三'

    def test_それ以外はそのまま(self):
        assert target.chinese_numeral('マンションA') == 'マンションA'


class TestToVerticalChars:
    """縦書き用の文字変換"""

    def test_ハイフンは番地の区切り(self):
        assert target.to_vertical_chars('1-2') == [
            ('一', False), ('|', True), ('二', False)]

    def test_数字の直後の長音記号は番地の区切り(self):
        assert target.to_vertical_chars('１ー２') == [
            ('一', False), ('|', True), ('二', False)]

    def test_カタカナの長音記号は区切りにしない(self):
        assert target.to_vertical_chars('センター') == [
            ('セ', False), ('ン', False), ('タ', False), ('｜', False)]

    def test_先頭の長音記号は区切りにしない(self):
        assert target.to_vertical_chars('ー') == [('｜', False)]


class TestBuildNames:
    """連名の作成"""

    def test_姓名ともに空の行を除く(self):
        df = target.build_names([
            ['山田', '太郎', '様'],
            ['', '', ''],
            ['', '', '様'],
            ['', '花子', '様'],
        ])
        assert df.values.tolist() == [['山田', '太郎', '様'], ['', '花子', '様']]

    def test_全員空なら0行(self):
        df = target.build_names([['', ''], ['', '']])
        assert len(df) == 0


class TestEditNames:
    """連名の文字数そろえ"""

    def test_姓が空なら全角スペースで埋め名の長さをそろえる(self):
        df = target.build_names([
            ['大阪', '熊左衛門', '様'],
            ['', 'さくら', '様'],
        ])
        assert target.edit_names(df) == ['大阪熊左衛門様', '　　さくら　様']

    def test_敬称の列が無い送り元の連名もそろえる(self):
        df = target.build_names([['日本', '太郎'], ['', '花子'], ['', '一']])
        assert target.edit_names(df) == ['日本太郎', '　　花子', '　　一　']

    def test_名が最長の人はそのまま(self):
        df = target.build_names([['山田', '一', '様'], ['山田', '一二三', '様']])
        assert target.edit_names(df) == ['山田一　　様', '山田一二三様']


class TestNameColumnsLayout:
    """送り元の連名のレイアウト"""

    @pytest.mark.parametrize('count', [1, 2, 3])
    def test_表にある人数はそのまま(self, count):
        base_x, side_width, font_size = target.name_columns_layout(
            count, target.OWNER_NAME_BASE_X, 0.4 * cm, 9.5)
        assert base_x == target.OWNER_NAME_BASE_X[count]
        assert side_width == 0.4 * cm
        assert font_size == 9.5

    @pytest.mark.parametrize('count', [4, 5])
    def test_表より多い人数は最大人数の幅に収める(self, count):
        base_x, side_width, font_size = target.name_columns_layout(
            count, target.OWNER_NAME_BASE_X, 0.4 * cm, 9.5)
        assert base_x == target.OWNER_NAME_BASE_X[3]
        assert side_width * (count - 1) == pytest.approx(0.4 * cm * 2)
        assert font_size < 9.5


class TestSendNameLayout:
    """宛先氏名のレイアウト（宛先住所と送り元住所の真ん中に置く）"""

    @staticmethod
    def bounds(address_line_count):
        # 送り元住所の一番右の列の右端、宛先住所の一番左の列の左端
        left = target.OWNER_ADDRESS_X + target.OWNER_ADDRESS_FONT_SIZE
        right = target.SEND_ADDRESS_X - target.SEND_ADDRESS_LINE_PITCH * (
            address_line_count - 1)
        return left, right

    @pytest.mark.parametrize('address_line_count', [1, 2, 3, 4])
    @pytest.mark.parametrize('count', [1, 2, 3, 4, 5, 6, 7])
    def test_氏名の列全体が住所の真ん中にくる(self, count, address_line_count):
        base_x, side_width, font_size = target.send_name_layout(
            count, address_line_count)
        block_left = base_x - side_width * (count - 1)
        block_right = base_x + font_size
        left, right = self.bounds(address_line_count)

        assert (block_left + block_right) / 2 == pytest.approx((left + right) / 2)
        # 住所と重ならない
        assert block_left - left >= target.SEND_NAME_MIN_GAP - 1e-6
        assert right - block_right >= target.SEND_NAME_MIN_GAP - 1e-6

    @pytest.mark.parametrize('count', [1, 2, 3, 4, 5])
    def test_住所が2行で5人までは文字を縮めない(self, count):
        _, side_width, font_size = target.send_name_layout(count, 2)
        assert side_width == target.SEND_NAME_SIDE_WIDTH
        assert font_size == target.SEND_NAME_FONT_SIZE

    @pytest.mark.parametrize('count', [6, 7])
    def test_6人以上は文字を縮める(self, count):
        _, _, font_size = target.send_name_layout(count, 2)
        assert font_size < target.SEND_NAME_FONT_SIZE

    def test_住所の行が増えると氏名が左に寄る(self):
        x2, _, _ = target.send_name_layout(2, 2)
        x3, _, _ = target.send_name_layout(2, 3)
        assert x3 < x2


class TestReadAddressCsv:
    """CSVの読み込み"""

    def test_ShiftJISのCSVを読み込める(self, tmp_path, sample_address_csv):
        path = tmp_path / 'address_list.csv'
        text = open(sample_address_csv, encoding='utf-8-sig').read()
        path.write_bytes(text.encode('cp932'))
        df = target.read_address_csv(str(path))
        assert len(df) == 7
        assert df.iloc[3]['氏名(名)'] == '熊左衛門'

    def test_サンプルCSVを読み込める(self, sample_address_csv):
        df = target.read_address_csv(sample_address_csv)
        assert len(df) == 7
        assert df.iloc[0]['氏名(姓)'] == '佐藤'
        # 空欄は空文字
        assert df.iloc[0]['会社名(会社欄)'] == ''

    def test_郵便番号の先頭の0を残す(self, tmp_path):
        path = tmp_path / 'address_list.csv'
        path.write_text(
            ','.join(target.REQUIRED_COLUMNS) + '\n'
            + '山田,太郎,0123456,北海道,札幌市,1-1\n',
            encoding='utf-8')
        df = target.read_address_csv(str(path))
        assert df.iloc[0]['郵便番号(自宅欄)'] == '0123456'

    def test_必須の列が無いとエラー(self, tmp_path):
        path = tmp_path / 'address_list.csv'
        path.write_text('氏名(姓),氏名(名)\n山田,太郎\n', encoding='utf-8')
        with pytest.raises(ValueError, match='郵便番号'):
            target.read_address_csv(str(path))


class TestBuildSendNames:
    """宛先氏名の組み立て"""

    def test_連名6まで読み込む(self):
        row = pd.Series({'氏名(姓)': '山田', '氏名(名)': '太郎', '敬称': '様'})
        for n in range(1, 7):
            area = '自宅欄' if n <= 3 else '会社欄'
            row[f'連名{n}(名:{area})'] = f'子{n}'
            row[f'連名{n}(敬称:{area})'] = 'ちゃん'
        df = target.build_send_names(row)
        assert len(df) == 7
        assert df.iloc[6].tolist() == ['', '子6', 'ちゃん']

    def test_連名の列が無くても本人だけで作れる(self):
        row = pd.Series({'氏名(姓)': '山田', '氏名(名)': '太郎', '敬称': '様'})
        df = target.build_send_names(row)
        assert df.values.tolist() == [['山田', '太郎', '様']]


class TestBuildOwnerNames:
    """送り元氏名の組み立て"""

    def test_連名が空なら本人だけ(self):
        row = pd.Series({
            '氏名(姓)': '日本', '氏名(名)': '太郎',
            '連名1(姓:自宅欄)': '', '連名1(名:自宅欄)': '',
            '連名2(姓:自宅欄)': '', '連名2(名:自宅欄)': '',
        })
        assert len(target.build_owner_names(row)) == 1

    def test_サンプルの送り元(self, sample_owner_csv):
        df_owner = target.read_address_csv(sample_owner_csv)
        df = target.build_owner_names(df_owner.iloc[0])
        assert df.values.tolist() == [['日本', '太郎'], ['', '花子'], ['', '一太郎']]


class TestCreatePdf:
    """PDF作成"""

    @pytest.mark.parametrize('layout', target.LAYOUT_MODES)
    def test_サンプルCSVから宛先の数だけページを作る(
            self, tmp_path, sample_address_csv, sample_owner_csv, layout):
        out = tmp_path / 'address.pdf'
        target.create_pdf(
            target.read_address_csv(sample_address_csv),
            target.read_address_csv(sample_owner_csv),
            layout=layout, fname=str(out))
        assert count_pdf_pages(out) == 7

    def test_連名が多い宛先や郵便番号が空の宛先でも作れる(
            self, tmp_path, sample_owner_csv):
        row = {c: '' for c in target.REQUIRED_COLUMNS}
        row.update({'氏名(姓)': '山田', '氏名(名)': '太郎', '敬称': '様',
                    '自宅住所(都道府県)': '東京都'})
        for n in range(1, 7):
            area = '自宅欄' if n <= 3 else '会社欄'
            row[f'連名{n}(名:{area})'] = f'子{n}'
            row[f'連名{n}(敬称:{area})'] = 'ちゃん'
        df_send = pd.DataFrame([row])

        out = tmp_path / 'address.pdf'
        target.create_pdf(df_send, target.read_address_csv(sample_owner_csv),
                          layout=target.LAYOUT_NONE, fname=str(out))
        assert count_pdf_pages(out) == 1

    def test_既定ではレイアウトを印刷しない注釈として載せる(
            self, tmp_path, sample_address_csv, sample_owner_csv):
        out = tmp_path / 'address.pdf'
        target.create_pdf(
            target.read_address_csv(sample_address_csv),
            target.read_address_csv(sample_owner_csv), fname=str(out))

        pages = layout_annotations(out)
        assert len(pages) == 7
        assert all(len(annots) == 1 for annots in pages)
        for (annot,) in pages:
            # Print フラグ（4）が無ければ印刷されない
            assert int(annot['/F']) & 4 == 0
            form = annot['/AP']['/N'].get_object()
            assert form['/Subtype'] == '/Form'
            assert '/XObject' in form['/Resources']
        # 見た目は全ページで1つを共有する（ファイルが大きくならない）
        assert len({annots[0]['/AP'].raw_get('/N').idnum for annots in pages}) == 1
        # 本文にはレイアウト画像を描かない
        assert not has_layout_image(out)

    def test_印刷用はレイアウトを本文に描き注釈は付けない(
            self, tmp_path, sample_address_csv, sample_owner_csv):
        out = tmp_path / 'address.pdf'
        target.create_pdf(
            target.read_address_csv(sample_address_csv),
            target.read_address_csv(sample_owner_csv),
            layout=target.LAYOUT_PRINT, fname=str(out))
        assert has_layout_image(out)
        assert all(annots == [] for annots in layout_annotations(out))
        # レイアウト画像は全ページで1つを共有する（ファイルが大きくならない）
        image_ids = {x.idnum
                     for page in PdfReader(out).pages
                     for x in page['/Resources']['/XObject'].values()}
        assert len(image_ids) == 1

    def test_レイアウトなしは画像も注釈も無い(
            self, tmp_path, sample_address_csv, sample_owner_csv):
        out = tmp_path / 'address.pdf'
        target.create_pdf(
            target.read_address_csv(sample_address_csv),
            target.read_address_csv(sample_owner_csv),
            layout=target.LAYOUT_NONE, fname=str(out))
        assert not has_layout_image(out)
        assert all(annots == [] for annots in layout_annotations(out))

    def test_不正なlayoutはエラー(self, tmp_path, sample_address_csv,
                               sample_owner_csv):
        with pytest.raises(ValueError, match='layout'):
            target.create_pdf(
                target.read_address_csv(sample_address_csv),
                target.read_address_csv(sample_owner_csv),
                layout=True, fname=str(tmp_path / 'address.pdf'))

    def test_送り元が0行ならエラー(self, tmp_path, sample_address_csv):
        df_owner = pd.DataFrame(columns=target.REQUIRED_COLUMNS)
        with pytest.raises(ValueError, match='送り元'):
            target.create_pdf(target.read_address_csv(sample_address_csv),
                              df_owner, layout=target.LAYOUT_NONE,
                              fname=str(tmp_path / 'address.pdf'))


class TestMain:
    """コマンド実行"""

    def test_カレントディレクトリのCSVからPDFを作る(
            self, tmp_path, monkeypatch, sample_address_csv, sample_owner_csv):
        shutil.copy(sample_address_csv, tmp_path)
        shutil.copy(sample_owner_csv, tmp_path)
        monkeypatch.chdir(tmp_path)

        assert target.main(['--layout']) == 0
        assert count_pdf_pages(tmp_path / 'address.pdf') == 7

    @pytest.mark.parametrize('args, annotated, inline', [
        ([], True, False),
        (['--layout'], False, True),
        (['--no-layout'], False, False),
    ])
    def test_レイアウトの出し方をオプションで切り替える(
            self, tmp_path, monkeypatch, sample_address_csv, sample_owner_csv,
            args, annotated, inline):
        shutil.copy(sample_address_csv, tmp_path)
        shutil.copy(sample_owner_csv, tmp_path)
        monkeypatch.chdir(tmp_path)

        assert target.main(args) == 0
        out = tmp_path / 'address.pdf'
        assert all(bool(a) == annotated for a in layout_annotations(out))
        assert has_layout_image(out) == inline

    def test_layoutとno_layoutは同時に指定できない(self):
        with pytest.raises(SystemExit) as e:
            target.main(['--layout', '--no-layout'])
        assert e.value.code == 2

    def test_CSVが無いとエラーメッセージを出して終了コード1(
            self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)

        assert target.main([]) == 1
        assert 'address_list.csv' in capsys.readouterr().err

    def test_ShiftJISのCSVからPDFを作る(
            self, tmp_path, monkeypatch,
            sample_address_csv, sample_owner_csv):
        for src in (sample_address_csv, sample_owner_csv):
            text = open(src, encoding='utf-8-sig').read()
            dst = tmp_path / src.rsplit('/', 1)[-1]
            dst.write_bytes(text.encode('cp932'))
        monkeypatch.chdir(tmp_path)

        assert target.main([]) == 0
        assert count_pdf_pages(tmp_path / 'address.pdf') == 7

    def test_UTF8でもShiftJISでも読めないCSVはエラーメッセージを出して終了コード1(
            self, tmp_path, monkeypatch, capsys,
            sample_address_csv, sample_owner_csv):
        shutil.copy(sample_owner_csv, tmp_path)
        # どちらの文字コードでも不正なバイト列を含む
        (tmp_path / 'address_list.csv').write_bytes(
            open(sample_address_csv, 'rb').read() + b'\x81\x20\n')
        monkeypatch.chdir(tmp_path)

        assert target.main([]) == 1
        assert 'UTF-8' in capsys.readouterr().err


class FakeCanvas:
    """drawString の呼び出しを記録するだけのCanvas"""

    def __init__(self):
        self.strings = []

    def setFont(self, *args):
        pass

    def drawString(self, x, y, text):
        self.strings.append((x, y, text))


class TestDrawSendAddress:
    """宛先住所の配置"""

    @pytest.fixture(autouse=True)
    def register_fonts(self, tmp_path):
        target.new_pdf(str(tmp_path / 'dummy.pdf'))

    @staticmethod
    def first_y_per_line(fake):
        """行（x座標）ごとの書き始めのy座標"""
        first = {}
        for x, y, _ in fake.strings:
            first.setdefault(round(x, 3), y)
        return list(first.values())

    def test_1行目は上部マージンをとった位置から書き始める(self):
        fake = FakeCanvas()
        target.draw_send_address(fake, ['東京都千代田区'])
        assert fake.strings[0][1] == target.SEND_ADDRESS_TOP_Y
        # 郵便番号（ベースライン 13cm）より十分下
        assert target.SEND_ADDRESS_TOP_Y <= 11.5 * cm

    def test_2行目以降は字下げして書き始める(self):
        fake = FakeCanvas()
        target.draw_send_address(fake, ['東京都千代田区', 'なんとか町', 'マンション'])
        indent = target.SEND_ADDRESS_CHAR_PITCH * target.SEND_ADDRESS_INDENT_CHARS
        assert self.first_y_per_line(fake) == pytest.approx([
            target.SEND_ADDRESS_TOP_Y,
            target.SEND_ADDRESS_TOP_Y - indent,
            target.SEND_ADDRESS_TOP_Y - indent,
        ])

    def test_字下げは2文字分(self):
        assert target.SEND_ADDRESS_INDENT_CHARS == 2


class TestCardType:
    """はがきの種類"""

    @pytest.fixture(autouse=True)
    def register_fonts(self, tmp_path):
        # フォント登録のため一度Canvasを作る
        target.new_pdf(str(tmp_path / 'dummy.pdf'))

    def test_レイアウト画像がすべて存在する(self):
        for card in target.CARD_TYPES.values():
            assert os.path.isfile(card.layout_image)

    def test_既定は年賀はがき(self):
        assert target.DEFAULT_CARD == 'nenga'

    def test_通常はがきは差出人郵便番号が下にずれる(self):
        nenga, normal = FakeCanvas(), FakeCanvas()
        target.draw_zipcode_owner(nenga, '1234567', target.CARD_TYPES['nenga'])
        target.draw_zipcode_owner(normal, '1234567', target.CARD_TYPES['normal'])

        assert [s[2] for s in normal.strings] == list('1234567')
        for (nx, ny, _), (mx, my, _) in zip(nenga.strings, normal.strings):
            # 約14.4mm下（PDFの座標は下が0）、約0.75mm右
            assert ny - my == pytest.approx(1.44 * cm)
            assert mx - nx == pytest.approx(0.075 * cm)

    def test_通常はがきは差出人の住所と氏名も下にずれる(self):
        owner_info = target.OwnerInfo(
            zipcode='1234567',
            address=target.edit_address(['東京都', '千代田区', '1-1']),
            names=target.build_names([['日本', '太郎'], ['', '花子']]),
        )
        nenga, normal = FakeCanvas(), FakeCanvas()
        target.draw_owner_info(nenga, owner_info, target.CARD_TYPES['nenga'])
        target.draw_owner_info(normal, owner_info, target.CARD_TYPES['normal'])

        assert len(nenga.strings) == len(normal.strings)
        for (nx, ny, nt), (mx, my, mt) in zip(nenga.strings, normal.strings):
            assert nt == mt
            # 郵便番号・住所・氏名すべてが同じだけ下にずれる（郵便番号との間隔が年賀はがきと同じ）
            assert ny - my == pytest.approx(1.44 * cm)

    def test_宛先の郵便番号の位置ははがきの種類で変わらない(self):
        # 宛先の郵便番号は draw_zipcode で描き、はがきの種類に依存しない
        fake = FakeCanvas()
        target.draw_zipcode(fake, '1234567')
        assert fake.strings[0][1] == 13 * cm

    @pytest.mark.parametrize('layout', target.LAYOUT_MODES)
    def test_通常はがきでPDFを作る(
            self, tmp_path, sample_address_csv, sample_owner_csv, layout):
        out = tmp_path / 'address.pdf'
        target.create_pdf(
            target.read_address_csv(sample_address_csv),
            target.read_address_csv(sample_owner_csv),
            layout=layout, fname=str(out), card='normal')
        assert count_pdf_pages(out) == 7

    def test_コマンドで通常はがきを指定できる(
            self, tmp_path, monkeypatch, sample_address_csv, sample_owner_csv):
        shutil.copy(sample_address_csv, tmp_path)
        shutil.copy(sample_owner_csv, tmp_path)
        monkeypatch.chdir(tmp_path)

        assert target.main(['--card', 'normal', '--layout']) == 0
        assert count_pdf_pages(tmp_path / 'address.pdf') == 7

    def test_存在しない種類はエラー(self):
        with pytest.raises(SystemExit) as e:
            target.main(['--card', 'unknown'])
        assert e.value.code == 2
