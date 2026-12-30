// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst,
  input wire data,
  output logic flag
);
reg [3:0] history;reg found;
always @(posedge clk or negedge rst) if(!rst) begin history<=0;found<=0;flag<=0;end
else begin history<={history[2:0],data};found<=({history[2:0],data}==4'b1011);flag<=found;end
endmodule
