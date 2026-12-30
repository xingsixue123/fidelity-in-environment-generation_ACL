module RefModule (input clk, input rst_n, input valid_in, input [7:0] data_in, output reg valid_out, output reg [15:0] data_out);

reg  pending;
reg [7:0] first;

always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin pending<=0;valid_out<=0;first<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) begin
   pending<=~pending;
   if(!pending) first<=data_in;
   else begin data_out<={first,data_in};valid_out<=1;end
  end
 end
end
endmodule
