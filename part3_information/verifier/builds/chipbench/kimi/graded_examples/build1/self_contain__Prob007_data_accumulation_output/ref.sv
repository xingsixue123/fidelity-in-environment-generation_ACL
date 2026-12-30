module RefModule(input clk,rst_n,input [7:0] data_in,input valid_a,ready_b,
 output ready_a,output reg valid_b,output reg [9:0] data_out);
 reg [1:0] count;assign ready_a=!valid_b|ready_b;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin count<=0;valid_b<=0;data_out<=0;end
  else begin
   if(valid_a&&ready_a)begin
    count<=(count==3)?0:count+1;
    data_out<=(count==0)?data_in:data_out+data_in;
    if(count==3)valid_b<=1;else if(valid_b&&ready_b)valid_b<=0;
   end else if(valid_b&&ready_b)valid_b<=0;
  end
 end
endmodule
