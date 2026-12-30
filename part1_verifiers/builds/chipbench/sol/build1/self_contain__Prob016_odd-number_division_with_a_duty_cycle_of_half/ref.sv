module RefModule (input clk_in, input rst, output wire clk_out7);

reg [2:0] cp,cn;
reg  clkp,clkn;
assign clk_out7=clkp|clkn;
always @(posedge clk_in or negedge rst) begin
 if(!rst) begin cp<=0;clkp<=0;end
 else begin
  cp<=cp==6?0:cp+1;
  if(cp==3) clkp<=1;
  if(cp==6) clkp<=0;
 end
end
always @(negedge clk_in or negedge rst) begin
 if(!rst) begin cn<=0;clkn<=0;end
 else begin
  cn<=cn==6?0:cn+1;
  if(cn==3) clkn<=1;
  if(cn==6) clkn<=0;
 end
end
endmodule
