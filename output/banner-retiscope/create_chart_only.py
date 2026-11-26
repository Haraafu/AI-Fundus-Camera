"""Export only the plots, for insertion into an exhibition banner."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter
import numpy as np

from create_charts import OUT, m, cm, n, percent, number, BLUE, GREEN, INK, MUTED


def export(fig, name):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for text in fig.findobj(matplotlib.text.Text):
        if text.get_visible() and text.get_text():
            bounds = text.get_window_extent(renderer)
            assert bounds.x0 >= -1 and bounds.x1 <= fig.bbox.x1 + 1, text.get_text()
            assert bounds.y0 >= -1 and bounds.y1 <= fig.bbox.y1 + 1, text.get_text()
    for extension in ('png', 'svg'):
        fig.savefig(OUT / f'{name}.{extension}', dpi=250, transparent=True)
    plt.close(fig)


fig, ax = plt.subplots(figsize=(9.6, 5.4))
fig.subplots_adjust(left=.225, right=.90, top=.95, bottom=.17)
labels = ['Akurasi', 'Sensitivitas DR', 'Spesifisitas', 'Precision DR', 'F1-score DR']
values = [m[k] for k in ['accuracy', 'sensitivity', 'specificity', 'precision_positive', 'f1_positive']]
y = np.arange(len(labels))
ax.barh(y, np.ones(len(labels)), height=.54, color='#edf0f5', zorder=1)
ax.barh(y, values, height=.54, color=[BLUE, GREEN, BLUE, GREEN, INK], zorder=2)
for i, value in enumerate(values):
    ax.text(value+.015, i, percent(value), va='center', weight='bold', size=13, color=INK)
ax.set_yticks(y, labels, fontsize=13)
ax.invert_yaxis()
ax.set_xlim(0,1.04)
ax.set_xticks(np.arange(0,1.01,.2))
ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.tick_params(axis='both', length=0, pad=10, labelsize=11)
for spine in ax.spines.values():
    spine.set_visible(False)
ax.set_xlabel('Persentase (%)', fontsize=11, labelpad=12)
fig.text(.225,.025,'Uji internal: 5.553 citra | Positif: DR | Ambang: 0,50',fontsize=9,color=MUTED)
export(fig,'grafik-metrik-saja')


fig, ax = plt.subplots(figsize=(7.2, 6.4))
fig.subplots_adjust(left=.24, right=.975, top=.80, bottom=.10)
colors = [[BLUE, '#edf2ff'], ['#edf2ff', GREEN]]
codes = [['TN', 'FP'], ['FN', 'TP']]
for row in range(2):
    for col in range(2):
        ax.add_patch(Rectangle((col-.5,row-.5),1,1,
                              facecolor=colors[row][col],edgecolor='white',linewidth=5))
        fg = 'white' if row == col else INK
        ax.text(col,row-.17,codes[row][col],ha='center',va='center',fontsize=15,color=fg)
        ax.text(col,row+.10,number(cm[row,col]),ha='center',va='center',fontsize=33,weight='bold',color=fg)
ax.set_xlim(-.5,1.5)
ax.set_ylim(1.5,-.5)
ax.set_aspect('equal')
ax.set_xticks([0,1],['No DR','DR'],fontsize=14)
ax.set_yticks([0,1],['No DR','DR'],fontsize=14)
ax.xaxis.tick_top()
ax.xaxis.set_label_position('top')
ax.set_xlabel('Prediksi model',fontsize=15,weight='bold',labelpad=15)
ax.set_ylabel('Label acuan',fontsize=15,weight='bold',labelpad=17)
ax.tick_params(axis='both',length=0,pad=12)
for spine in ax.spines.values():
    spine.set_visible(False)
fig.text(.24,.035,'Jumlah citra | n = 5.553 | Ambang: 0,50',fontsize=10,color=MUTED)
export(fig,'grafik-confusion-matrix-saja')

with ZipFile(OUT/'retiscope-grafik-saja.zip','w',ZIP_DEFLATED) as archive:
    for stem in ['grafik-metrik-saja','grafik-confusion-matrix-saja']:
        for extension in ['png','svg']:
            archive.write(OUT/f'{stem}.{extension}',f'{stem}.{extension}')
print('Exported 2 chart-only figures as transparent PNG and vector SVG.')
