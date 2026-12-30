module RefModule (input clk, input rst_n, input valid_in, input [7:0] data_in, output reg valid_out, output reg [11:0] data_out);

reg [1:0] count;
reg [7:0] first;
reg [3:0] tail;


always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin count<=0;first<=0;tail<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) case(count)
   0:begin first<=data_in;count<=1;end
   1:begin tail<=data_in[3:0];data_out<={first,data_in[7:4]};valid_out<=1;count<=2;end
   2:begin data_out<={tail,data_in};valid_out<=1;count<=0;end
  endcase
 end
end
endmodule
