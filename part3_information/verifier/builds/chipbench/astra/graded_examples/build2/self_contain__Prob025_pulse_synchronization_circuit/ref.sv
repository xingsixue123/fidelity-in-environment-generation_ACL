// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk_fast,
    input wire clk_slow,
    input wire rst_n,
    input wire data_in,
    output logic data_out);
reg toggle,s1,s2,s3;
assign data_out=s2^s3;
always @(posedge clk_fast or negedge rst_n) begin
  if(!rst_n) begin toggle<=0; end
  else begin if(data_in)toggle<=!toggle; end
end
always @(posedge clk_slow or negedge rst_n) begin
  if(!rst_n) begin s1<=0;s2<=0;s3<=0; end
  else begin s1<=toggle;s2<=s1;s3<=s2; end
end
endmodule
