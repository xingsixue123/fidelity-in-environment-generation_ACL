`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    output reg [3:0] gray_out
);
reg phase;reg [3:0] binary;
always @(posedge clk or negedge rst_n) if(!rst_n) begin phase<=0;binary<=0;gray_out<=0;end
else begin phase<=!phase;if(phase)begin binary<=binary+4'd1;gray_out<=((binary+4'd1)>>1)^(binary+4'd1);end end
endmodule
