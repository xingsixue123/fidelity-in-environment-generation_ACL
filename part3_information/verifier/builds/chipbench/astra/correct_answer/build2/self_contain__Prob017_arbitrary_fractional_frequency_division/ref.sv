`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule #(parameter M_N=8'd87, c89=8'd24, div_e=5'd8, div_o=5'd9) (
    input wire clk_in,
    input wire rst,
    output logic clk_out
);

integer cycle_count,period_count;
reg odd;
wire [4:0] period=odd?div_o:div_e;
always @(posedge clk_in or negedge rst)
 if(!rst)begin cycle_count<=0;period_count<=0;odd<=0;clk_out<=0;end
 else begin
  cycle_count<=(cycle_count==M_N-1)?0:cycle_count+1;
  if(cycle_count==c89-1)odd<=1;else if(cycle_count==M_N-1)odd<=0;
  period_count<=(period_count==period-1)?0:period_count+1;
  clk_out<=(period_count<=(period>>2)+1);
 end
endmodule
