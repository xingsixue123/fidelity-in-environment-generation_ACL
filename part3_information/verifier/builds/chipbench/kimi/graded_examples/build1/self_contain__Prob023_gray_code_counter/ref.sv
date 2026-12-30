module RefModule(input clk,rst_n,output reg [3:0] gray_out);
 reg [3:0] binary,incremented;wire [3:0] gray=(incremented>>1)^incremented;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin binary<=0;incremented<=0;gray_out<=0;end
  else begin binary<={gray[3],gray[3]^gray[2],gray[3]^gray[2]^gray[1],^gray};incremented<=binary+1;gray_out<=gray;end
 end
endmodule
