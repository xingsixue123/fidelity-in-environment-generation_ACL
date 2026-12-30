module RefModule(input clk,rst_n,input [3:0] mul_a,mul_b,output reg [7:0] mul_out);
 reg [7:0] pp0,pp1,pp2,pp3;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin pp0<=0;pp1<=0;pp2<=0;pp3<=0;mul_out<=0;end
  else begin pp0<=mul_b[0]?mul_a:0;pp1<=mul_b[1]?(mul_a<<1):0;pp2<=mul_b[2]?(mul_a<<2):0;pp3<=mul_b[3]?(mul_a<<3):0;mul_out<=pp0+pp1+pp2+pp3;end
 end
endmodule
