// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  output logic data
);
reg [5:0] seq;
always @(posedge clk or negedge rst_n) if(!rst_n) begin seq<=6'b001011;data<=0;end
else begin data<=seq[5];seq<={seq[4:0],seq[5]};end
endmodule
