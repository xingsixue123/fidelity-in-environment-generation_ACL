// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [3:0] mul_a,
    input wire [3:0] mul_b,
    output logic [7:0] mul_out);
reg [7:0] product;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin product<=0;mul_out<=0; end
  else begin product<=mul_a*mul_b;mul_out<=product; end
end
endmodule
