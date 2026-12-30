module RefModule (input clk, input rst_n, input valid_a, input ready_b, input [7:0] data_in, output wire ready_a, output reg valid_b, output reg [9:0] data_out);

reg [1:0] count;


assign ready_a=!(valid_b&&!ready_b);
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin count<=0;data_out<=0;valid_b<=0;end
 else begin
  if(valid_b&&ready_b) valid_b<=0;
  if(valid_a&&ready_a) begin
   if(count==0) data_out<=data_in;
   else data_out<=data_out+data_in;
   if(count==3) begin valid_b<=1;count<=0;end
   else count<=count+1;
  end
 end
end
endmodule
