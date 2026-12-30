module RefModule(input clk,rst_n,input [7:0] a,b,c,output reg [7:0] d);
 reg [7:0] ab,c_d;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin ab<=0;c_d<=0;d<=0;end
  else begin ab<=(a<b)?a:b;c_d<=c;d<=(ab<c_d)?ab:c_d;end
 end
endmodule
