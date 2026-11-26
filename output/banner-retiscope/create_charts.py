"""Reproduce exhibition charts from the active binary model's saved report."""
from pathlib import Path
import csv
import hashlib
import json
import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import PercentFormatter
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT / 'data/kaggle-results/combined-binary-v1/completed/combined_dr_binary_b3_v1/report.json'
report = json.loads(SOURCE.read_text(encoding='utf-8'))
m = report['metrics']['test']
cm = np.asarray(m['confusion_matrix'], dtype=int)
tn, fp, fn, tp = map(int, cm.ravel())
n = int(cm.sum())
assert report['class_names'] == ['No DR', 'DR']
assert report['positive_class'] == 'DR' and report['decision_threshold'] == .5
assert n == report['split_sizes']['test']
checks = {
    'accuracy': (tp + tn) / n,
    'sensitivity': tp / (tp + fn),
    'specificity': tn / (tn + fp),
    'precision_positive': tp / (tp + fp),
    'f1_positive': 2 * tp / (2 * tp + fp + fn),
}
for key, value in checks.items():
    assert math.isclose(value, m[key], rel_tol=1e-12), key

BLUE, GREEN, INK = '#2a64f6', '#3a8461', '#212429'
MUTED, LINE, PALE, LIGHTGREEN = '#626b78', '#dce2eb', '#eef3ff', '#ecf5f0'
plt.rcParams.update({
    'font.family': 'Arial', 'font.size': 10, 'text.color': INK,
    'axes.labelcolor': MUTED, 'xtick.color': MUTED, 'ytick.color': INK,
    'axes.edgecolor': LINE, 'pdf.fonttype': 42, 'ps.fonttype': 42,
    'svg.fonttype': 'path', 'savefig.facecolor': 'white',
})

def number(value):
    return f'{int(value):,}'.replace(',', '.')

def percent(value, digits=2):
    return f'{100 * value:.{digits}f}%'.replace('.', ',')

def box(fig, x, y, w, h, color, edge=None):
    fig.add_artist(FancyBboxPatch((x, y), w, h,
        boxstyle='round,pad=0.009,rounding_size=0.012',
        transform=fig.transFigure, facecolor=color,
        edgecolor=edge or color, linewidth=.7, zorder=-2))

def brand(fig, y=.946):
    logo = OUT / 'retiscope-logo.png'
    if logo.exists():
        ax = fig.add_axes([.047, y - .018, .037, .04])
        ax.imshow(plt.imread(logo))
        ax.axis('off')
    fig.text(.090, y, 'Retiscope', size=15, weight='bold', va='center')
    fig.text(.95, y, 'EVALUASI MODEL', size=8, weight='bold', color=MUTED, ha='right', va='center')

def save(fig, stem, dpi):
    fig.canvas.draw()
    # Every visible text must remain inside its figure canvas.
    renderer = fig.canvas.get_renderer()
    bounds = fig.bbox
    for text in fig.findobj(matplotlib.text.Text):
        if not text.get_visible() or not text.get_text():
            continue
        extent = text.get_window_extent(renderer)
        assert extent.x0 >= bounds.x0 - 1 and extent.x1 <= bounds.x1 + 1, text.get_text()
        assert extent.y0 >= bounds.y0 - 1 and extent.y1 <= bounds.y1 + 1, text.get_text()
    for ext in ['png', 'svg', 'pdf']:
        fig.savefig(OUT / f'{stem}.{ext}', dpi=dpi, metadata={'Creator': 'Retiscope model evaluation'})
    plt.close(fig)

def performance_board():
    fig = plt.figure(figsize=(12, 7.5), facecolor='white')
    brand(fig)
    fig.text(.05, .864, 'Kinerja model skrining retinopati diabetik', size=23, weight='bold')
    fig.text(.05, .824, f'EfficientNetB3  |  {number(n)} citra uji  |  Kelas positif: DR  |  Ambang keputusan: 0,50', size=10.5, color=MUTED)
    cards = [
        ('AKURASI', percent(m['accuracy']), 'Prediksi benar keseluruhan', BLUE),
        ('SENSITIVITAS DR', percent(m['sensitivity']), 'True positive rate / recall', GREEN),
        ('SPESIFISITAS', percent(m['specificity']), 'True negative rate', GREEN),
        ('ROC-AUC', f"{m['roc_auc']:.3f}".replace('.', ','), 'Luas di bawah kurva ROC', BLUE),
    ]
    for i, (label, value, detail, color) in enumerate(cards):
        x = .05 + i * .229
        box(fig, x, .663, .214, .119, PALE if color == BLUE else LIGHTGREEN)
        fig.text(x + .014, .755, label, size=8.3, color=color, weight='bold')
        fig.text(x + .014, .706, value, size=26, color=color, weight='bold')
        fig.text(x + .014, .681, detail, size=8, color=MUTED)

    fig.text(.05, .604, 'Hasil prediksi vs. label acuan', size=14, weight='bold')
    fig.text(.05, .576, 'Confusion matrix - jumlah citra', size=9, color=MUTED)
    # Labels are deliberately explicit: rows = truth, columns = prediction.
    left, bottom, width, height = .122, .183, .342, .31
    cell_w, cell_h = width / 2, height / 2
    for r, c, short, label, color in [
        (0, 0, 'TN', 'True negative', BLUE), (0, 1, 'FP', 'False positive', PALE),
        (1, 0, 'FN', 'False negative', PALE), (1, 1, 'TP', 'True positive', GREEN),
    ]:
        x = left + c * cell_w
        y = bottom + (1-r) * cell_h
        box(fig, x + .004, y + .006, cell_w - .012, cell_h - .018, color)
        fg = 'white' if short in ['TN', 'TP'] else INK
        fig.text(x + cell_w/2, y + cell_h*.72, f'{short}  |  {label}', size=8, ha='center', color=fg)
        fig.text(x + cell_w/2, y + cell_h*.38, number(cm[r, c]), size=26, ha='center', weight='bold', color=fg)
    for c, label in enumerate(['Prediksi No DR', 'Prediksi DR']):
        fig.text(left + (c+.5)*cell_w, .518, label, size=9, ha='center', weight='bold')
    fig.text(.105, bottom + 1.5*cell_h, 'Acuan\nNo DR', size=9, ha='right', va='center')
    fig.text(.105, bottom + .5*cell_h, 'Acuan\nDR', size=9, ha='right', va='center')
    fig.text(.122, .149, f'No DR: {number(tn+fp)} citra  |  DR: {number(tp+fn)} citra', size=8.5, color=MUTED)

    fig.text(.525, .604, 'Seberapa banyak DR terdeteksi?', size=14, weight='bold')
    fig.text(.525, .565, f'{number(tp)} dari {number(tp+fn)} citra DR terdeteksi benar', size=11, color=GREEN, weight='bold')
    ax = fig.add_axes([.525, .437, .421, .078])
    ax.barh([0], [tp/(tp+fn)], color=GREEN, height=.68)
    ax.barh([0], [fn/(tp+fn)], left=[tp/(tp+fn)], color='#e5e9ef', height=.68)
    ax.text(tp/(tp+fn)/2, 0, percent(tp/(tp+fn)), ha='center', va='center', color='white', weight='bold', size=14)
    ax.text(tp/(tp+fn)+fn/(tp+fn)/2, 0, percent(fn/(tp+fn)), ha='center', va='center', color=INK, size=14, weight='bold')
    ax.set_xlim(0, 1)
    ax.axis('off')
    fig.text(.525, .425, f'Terdeteksi benar (TP): {number(tp)}', size=8.5, color=GREEN, weight='bold')
    fig.text(.946, .425, f'Terlewat (FN): {number(fn)}', size=8.5, color=MUTED, ha='right')
    fig.text(.525, .365, 'Metrik kelas positif (DR)', size=10, weight='bold')
    rows = [
        ('Precision', percent(m['precision_positive']), 'TP / seluruh prediksi DR'),
        ('F1-score', percent(m['f1_positive']), 'Harmonik precision dan recall'),
        ('Prediksi positif', percent((tp+fp)/n), f'{number(tp+fp)} dari {number(n)} citra diprediksi DR'),
    ]
    for i, (label, value, detail) in enumerate(rows):
        y = .319 - i*.069
        fig.text(.525, y, label, size=10)
        fig.text(.946, y, value, size=12, ha='right', color=BLUE, weight='bold')
        fig.text(.525, y-.025, detail, size=8.2, color=MUTED)
    fig.add_artist(plt.Line2D([.05,.95], [.115,.115], transform=fig.transFigure, color=LINE, linewidth=.8))
    fig.text(.05, .080, 'Evaluasi internal pada benchmark historis yang telah ditinjau; belum merupakan validasi klinis eksternal.', size=8.5, color=MUTED)
    fig.text(.05, .052, 'Sumber: laporan uji combined-dr-binary-b3-v1, Kaggle v3. No DR berarti tidak ada DR menurut label dataset.', size=8, color=MUTED)
    save(fig, 'retiscope-metrik-banner', 250)

def positivity_chart():
    fig = plt.figure(figsize=(12, 6), facecolor='white')
    brand(fig, .933)
    fig.text(.05, .805, 'Kemampuan mendeteksi citra positif DR', size=24, weight='bold')
    fig.text(.05, .747, 'Sensitivitas / true positive rate pada ambang keputusan 0,50', size=11, color=MUTED)
    fig.text(.05, .57, percent(m['sensitivity']), size=52, color=GREEN, weight='bold')
    fig.text(.365, .617, f'{number(tp)} dari {number(tp+fn)}', size=24, weight='bold')
    fig.text(.365, .558, 'citra berlabel DR berhasil terdeteksi', size=13, color=MUTED)
    ax = fig.add_axes([.05,.337,.9,.13])
    ax.barh([0], [tp], color=GREEN, height=.72)
    ax.barh([0], [fn], left=[tp], color='#e5e9ef', height=.72)
    ax.text(tp/2, 0, f'{percent(m["sensitivity"])} terdeteksi', color='white', size=16, weight='bold', ha='center', va='center')
    ax.text(tp+fn/2, 0, f'{percent(1-m["sensitivity"])} terlewat', color=INK, size=16, weight='bold', ha='center', va='center')
    ax.set_xlim(0,tp+fn)
    ax.axis('off')
    fig.text(.05,.290,f'True positive (TP): {number(tp)} citra',color=GREEN,size=12,weight='bold')
    fig.text(.95,.290,f'False negative (FN): {number(fn)} citra',color=MUTED,size=12,ha='right')
    fig.text(.05,.197,f'Data uji keseluruhan: {number(n)} citra  |  Akurasi: {percent(m["accuracy"])}  |  ROC-AUC: {m["roc_auc"]:.3f}'.replace('0.853','0,853'),size=10,color=MUTED)
    fig.add_artist(plt.Line2D([.05,.95], [.153,.153], transform=fig.transFigure, color=LINE, linewidth=.8))
    fig.text(.05,.104,'Evaluasi internal pada benchmark historis yang telah ditinjau; belum merupakan validasi klinis eksternal.',size=8.5,color=MUTED)
    fig.text(.05,.064,'Sumber: laporan uji combined-dr-binary-b3-v1, Kaggle v3. DR mencakup grade 1-4 menurut label dataset.',size=8.5,color=MUTED)
    save(fig,'retiscope-deteksi-positif-dr',200)

if __name__ == '__main__':
    performance_board()
    positivity_chart()
    export = {
        'model_version': 'combined-dr-binary-b3-v1-kaggle-v3',
        'source_report': str(SOURCE),
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'positive_class': report['positive_class'],
        'decision_threshold': report['decision_threshold'],
        'test_policy': report['test_policy'],
        'test_images': n, 'true_positive': tp, 'true_negative': tn,
        'false_positive': fp, 'false_negative': fn,
        'metrics': {key: m[key] for key in ['accuracy','sensitivity','specificity','precision_positive','f1_positive','macro_f1','roc_auc','average_precision']},
        'predicted_positive_rate': (tp+fp)/n,
        'actual_positive_fraction_in_test': (tp+fn)/n,
        'roc_curve_status': 'Not plotted: per-image probabilities are absent locally. The AUC is quoted from the saved test report.',
        'validation': 'All confusion-matrix counts and threshold-based metrics independently recomputed and matched to report.',
    }
    (OUT/'metrik-terverifikasi.json').write_text(json.dumps(export,indent=2),encoding='utf-8')
    with (OUT/'metrik-retiscope.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow(['metric','value','split','positive_class','threshold'])
        for key in ['true_positive','true_negative','false_positive','false_negative','test_images']:
            writer.writerow([key,export[key],'test','DR',.5])
        for key,value in export['metrics'].items():
            writer.writerow([key,value,'test','DR',.5])
        writer.writerow(['predicted_positive_rate',export['predicted_positive_rate'],'test','DR',.5])
    print(json.dumps(export,indent=2))
