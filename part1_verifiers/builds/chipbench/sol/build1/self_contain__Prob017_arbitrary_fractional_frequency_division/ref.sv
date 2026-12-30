module RefModule (input clk_in, input rst, output reg clk_out);

reg [6:0] cyc_cnt;
reg [3:0] in_cnt;
reg  parity;

wire [3:0] div=parity?9:8;
always @(posedge clk_in or negedge rst) begin
 if(!rst) begin cyc_cnt<=0;in_cnt<=0;parity<=0;clk_out<=0;end
 else begin
  clk_out<=in_cnt<=((div>>2)+1);
  if(in_cnt==div-1) in_cnt<=0;
  else in_cnt<=in_cnt+1;
  if(cyc_cnt==86) cyc_cnt<=0;
  else cyc_cnt<=cyc_cnt+1;
  if(cyc_cnt==23||cyc_cnt==86) parity<=~parity;
 end
end
endmodule
