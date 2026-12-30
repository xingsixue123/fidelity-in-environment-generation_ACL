`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst,
 input wire data,
 output logic flag
);

integer ones;
always @* flag=rst&&(ones==4);
always @(posedge clk or negedge rst)
 if(!rst) ones<=0;
 else if(ones==4) ones<=data?1:0;
 else if(data) ones<=ones+1;

endmodule
