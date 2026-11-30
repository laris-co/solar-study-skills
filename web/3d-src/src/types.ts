export type Photo = 1 | 2;
export type Vector = { x: number; y: number; z: number };
export type Panel = Vector & { az: number; tilt: number };
export type GroupId = 'A' | 'B' | 'R' | 'L1' | 'L2';
export type PanelGroup = { id: GroupId; label: string; color: string; panels: Panel[]; normal: Vector };
export type Obstacle = Vector & { w: number; h: number; d: number; type: 'east' | 'front' | 'back' | 'tree' };
