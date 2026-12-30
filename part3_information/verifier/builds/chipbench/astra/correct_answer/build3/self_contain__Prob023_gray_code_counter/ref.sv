`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 output logic [4-1:0] gray_out
);

reg [3:0] binary_count; reg phase;
always @* gray_out=binary_count^(binary_count>>1);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin binary_count<=0; phase<=0; end
 else begin phase<=!phase; if(phase) binary_count<=binary_count+1'b1; end

endmodule
