// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] a,
    input wire [7:0] b,
    input wire [7:0] c,
    output logic [7:0] d);
reg [7:0] minimum;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin minimum<=0;d<=0; end
  else begin minimum <= (a<b)?((a<c)?a:c):((b<c)?b:c);d<=minimum; end
end
endmodule
