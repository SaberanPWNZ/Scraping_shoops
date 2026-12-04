import {
	Interaction,
	Tooltip,
	type Chart,
	type ChartType,
	type InteractionItem,
	type InteractionModeFunction,
	type TooltipPositionerFunction
} from 'chart.js';
import { getRelativePosition } from 'chart.js/helpers';
import { pointIndexAt, type ChartPoint } from './priceChart';

declare module 'chart.js' {
	interface InteractionModeMap {
		priceInForce: InteractionModeFunction;
	}
	interface TooltipPositionerMap {
		cursor: TooltipPositionerFunction<ChartType>;
	}
}

export const RRP_LABEL = 'РРЦ';

export const hoveredAt = new WeakMap<object, number>();

// Steps of different partners never share an x, so built-in modes show one partner at a time.
const priceInForce: InteractionModeFunction = (chart, event) => {
	const position = getRelativePosition(event, chart as Chart);
	const x = chart.scales.x.getValueForPixel(position.x);
	if (x === undefined) return [];
	hoveredAt.set(chart, x);
	const items: InteractionItem[] = [];
	chart.data.datasets.forEach((dataset, datasetIndex) => {
		if (!chart.isDatasetVisible(datasetIndex)) return;
		const points = dataset.data as unknown as ChartPoint[];
		const index = pointIndexAt(points, x);
		if (dataset.label === RRP_LABEL && Number.isNaN(points[index]?.y)) return;
		if (index >= 0) items.push({ element: chart.getDatasetMeta(datasetIndex).data[index], datasetIndex, index });
	});
	return items;
};

Interaction.modes.priceInForce = priceInForce;

Tooltip.positioners.cursor = (_elements, eventPosition) => eventPosition;
