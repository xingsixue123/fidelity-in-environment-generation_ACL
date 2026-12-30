module RefModule #(parameter M_N=8'd87,c89=8'd24,div_e=5'd8,div_o=5'd9)(input clk_in,rst,output reg clk_out);
 reg [3:0] phase;reg [6:0] cycle;reg odd;
 always @(posedge clk_in or negedge rst)begin
  if(!rst)begin phase<=0;cycle<=0;odd<=0;clk_out<=0;end
  else begin
   phase<=odd?((phase==div_o-1)?0:phase+1):((phase==div_e-1)?0:phase+1);
   cycle<=(cycle==M_N-1)?0:cycle+1;
   if(cycle==M_N-1||cycle==c89-1)odd<=~odd;
   clk_out<=odd?(phase<=((div_o>>2)+1)):(phase<=((div_e>>2)+1));
  end
 end
endmodule
