// Behavioral oracle derived from the task prompt.
module RefModule #(parameter M_N=8'd87, parameter c89=8'd24, parameter div_e=5'd8, parameter div_o=5'd9) (
    input wire clk_in,
    input wire rst,
    output logic clk_out
);
integer cyc_cnt,in_period; reg odd_period;
wire [4:0] period=odd_period?div_o:div_e;
always @(posedge clk_in or negedge rst) begin
 if(!rst) begin cyc_cnt<=0; in_period<=0; odd_period<=0; clk_out<=0; end
 else begin
  clk_out<=in_period<=((period>>2)+1);
  if(in_period==period-1) in_period<=0; else in_period<=in_period+1;
  if(cyc_cnt==M_N-1) cyc_cnt<=0; else cyc_cnt<=cyc_cnt+1;
  if(cyc_cnt==c89-1 || cyc_cnt==M_N-1) odd_period<=!odd_period;
 end
end
endmodule
