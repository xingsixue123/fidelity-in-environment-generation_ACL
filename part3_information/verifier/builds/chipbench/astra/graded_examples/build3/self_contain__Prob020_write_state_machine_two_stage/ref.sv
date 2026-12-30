`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag
);
integer state;
always @* flag=rst&&(state==4);
always @(posedge clk or negedge rst)
 if(!rst) state<=0;
 else if(state==4) state<=data?1:0;
 else if(data) state<=state+1;
endmodule
