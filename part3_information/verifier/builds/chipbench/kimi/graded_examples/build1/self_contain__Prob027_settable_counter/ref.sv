module RefModule(input clk,rst_n,set,input [3:0] set_num,output reg zero,output reg [3:0] number);
 reg [3:0] count;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin zero<=0;number<=0;count<=0;end
  else begin zero<=(count==0);number<=count;if(set)count<=set_num;else count<=count+1;end
 end
endmodule
