// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire [7:0] a,
  input wire [7:0] b,
  input wire [7:0] c,
  output logic [7:0] d
);
reg [7:0] stage1;
always @(posedge clk or negedge rst_n) if(!rst_n) begin stage1<=0;d<=0;end
else begin stage1<=(a<b ? (a<c?a:c) : (b<c?b:c));d<=stage1;end
endmodule
