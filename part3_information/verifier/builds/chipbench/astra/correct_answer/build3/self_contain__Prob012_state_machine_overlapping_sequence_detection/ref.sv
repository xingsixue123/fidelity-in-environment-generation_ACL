`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst,
 input wire data,
 output logic flag
);

reg [3:0] history;
reg pending;
always @(posedge clk or negedge rst)
 if(!rst) begin history<=0; pending<=0; flag<=0; end
 else begin
  history<={history[2:0],data};
  pending<=({history[2:0],data}==4'b1011);
  flag<=pending;
 end

endmodule
