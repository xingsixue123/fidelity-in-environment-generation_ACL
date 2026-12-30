// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out7);
integer count;reg p,n;
assign clk_out7=p|n;
always @(posedge clk_in or negedge rst) begin
  if(!rst) begin count<=0;p<=0; end
  else begin count<=(count==6)?0:count+1;if(count==3)p<=1;else if(count==6)p<=0; end
end
always @(negedge clk_in or negedge rst) if(!rst)n<=0;else if(count==3)n<=1;else if(count==6)n<=0;
endmodule
