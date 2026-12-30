// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out);
reg phase;reg [3:0] count;wire [3:0] next_count=count+1'b1;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin phase<=0;count<=0;gray_out<=0; end
  else begin phase<=!phase;if(phase)begin count<=next_count;gray_out<=next_count^(next_count>>1);end end
end
endmodule
