`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk_in,
 input wire rst,
 output logic clk_out7
);

integer phase; reg p,n;
always @* clk_out7=p|n;
always @(posedge clk_in or negedge rst)
 if(!rst) begin phase<=0; p<=0; end
 else begin phase<=(phase==6)?0:phase+1; if(phase==3) p<=1; else if(phase==6) p<=0; end
always @(negedge clk_in or negedge rst)
 if(!rst) n<=0; else if(phase==3) n<=1; else if(phase==6) n<=0;

endmodule
