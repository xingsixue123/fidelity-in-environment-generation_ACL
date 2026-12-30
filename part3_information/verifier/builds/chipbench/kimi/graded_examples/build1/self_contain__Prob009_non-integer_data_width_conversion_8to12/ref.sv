module RefModule(input clk,rst_n,valid_in,input [7:0] data_in,output reg valid_out,output reg [11:0] data_out);
 reg [1:0] count;reg [7:0] first,second;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin valid_out<=0;data_out<=0;count<=0;first<=0;second<=0;end
  else begin valid_out<=0;if(valid_in)case(count)
   0:begin first<=data_in;count<=1;end
   1:begin second<=data_in;data_out<={first,data_in[7:4]};valid_out<=1;count<=2;end
   default:begin data_out<={second[3:0],data_in};valid_out<=1;count<=0;end
  endcase end
 end
endmodule
