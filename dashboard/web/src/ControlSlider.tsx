import {Slider} from '@astryxdesign/core/Slider';
import type {Control} from './simulation';

const decimals = (step: number) => String(step).split('.')[1]?.length ?? 0;

function show({step, unit}: Control, value: number) {
  const text = value.toFixed(decimals(step)).replace('-', '−');
  return unit.startsWith('°') ? text + unit : `${text} ${unit}`;
}

export function ControlSlider({control, value, isDisabled, onChange, onChangeEnd}: {
  control: Control; value: number; isDisabled: boolean;
  onChange: (value: number) => void; onChangeEnd?: () => void;
}) {
  return (
    <Slider
      label={control.label}
      min={control.min}
      max={control.max}
      step={control.step}
      value={value}
      valueDisplay="text"
      marks={control.min < 0 ? [{value: 0}] : undefined}
      formatValue={v => show(control, v)}
      isDisabled={isDisabled}
      width="100%"
      onChange={(v: number) => onChange(Number(v.toFixed(decimals(control.step))))}
      onChangeEnd={onChangeEnd}
    />
  );
}
