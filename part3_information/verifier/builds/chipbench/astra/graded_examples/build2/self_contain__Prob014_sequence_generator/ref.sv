// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic data);
integer pos;localparam [5:0] pattern=6'b001011;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin pos<=0;data<=0; end
  else begin data<=pattern[5-pos];pos<=(pos==5)?0:pos+1; end
end
endmodule
