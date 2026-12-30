`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] data_in,
    input wire valid_a,
    input wire ready_b,
    output reg ready_a,
    output reg valid_b,
    output reg [9:0] data_out
);
reg [1:0] count;
always @* ready_a=!(valid_b && !ready_b);
always @(posedge clk or negedge rst_n)if(!rst_n)begin count<=0;valid_b<=0;data_out<=0;end
else if(ready_a) begin
valid_b<=0;
if(valid_a) begin data_out<=(count==0)?{2'b0,data_in}:data_out+data_in;count<=count+1'b1;if(count==3)valid_b<=1;end
end
endmodule
