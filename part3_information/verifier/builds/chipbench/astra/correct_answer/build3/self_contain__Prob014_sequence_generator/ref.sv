`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 output logic data
);

integer phase;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin phase<=0; data<=0; end
 else begin data<=((6'b001011>>(5-phase))&1); phase<=(phase==5)?0:phase+1; end

endmodule
