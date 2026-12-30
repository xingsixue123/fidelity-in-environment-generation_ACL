`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk_in,
 input wire rst,
 output logic clk_out
);

parameter M_N=87, c89=24, div_e=8, div_o=9;
integer global_phase,period_phase; reg odd;
wire [31:0] period_length=odd?div_o:div_e;
always @(posedge clk_in or negedge rst)
 if(!rst) begin global_phase<=0; period_phase<=0; odd<=0; clk_out<=0; end
 else begin
  global_phase<=(global_phase==M_N-1)?0:global_phase+1;
  if(global_phase==c89-1) odd<=1; else if(global_phase==M_N-1) odd<=0;
  period_phase<=(period_phase==period_length-1)?0:period_phase+1;
  clk_out<=period_phase<=((period_length>>2)+1);
 end

endmodule
