`timescale 1ns/1ps
module RefModule #(parameter M_N=8'd87, c89=8'd24, div_e=5'd8, div_o=5'd9)(
    input wire clk_in,
    input wire rst,
    output logic clk_out);
integer cycle_count,period_count;
wire [4:0] period_length=(cycle_count<c89)?div_e:div_o;
always @(posedge clk_in or negedge rst)
 if(!rst) begin cycle_count<=0; period_count<=0; clk_out<=0; end
 else begin
  cycle_count<=(cycle_count==M_N-1)?0:cycle_count+1;
  period_count<=(period_count==period_length-1)?0:period_count+1;
  clk_out<=(period_count<=((period_length>>2)+1));
 end
endmodule
