// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  output logic [3:0] Q
);
always @(posedge clk or negedge rst_n) if(!rst_n) Q<=0;else Q<={~Q[0],Q[3:1]};
endmodule
