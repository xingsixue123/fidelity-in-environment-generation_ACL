`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [7:0] read_addr,
    input wire [7:0] write_addr,
    input wire [3:0] write_data,
    output reg [3:0] read_data
);
reg [3:0] mem[0:7];integer x;
always @(posedge clk or negedge rst_n) if(!rst_n)begin read_data<=0;for(x=0;x<8;x=x+1)mem[x]<=0;end
else begin if(write_en && write_addr<8)mem[write_addr]<=write_data;
if(read_en && read_addr<8)read_data<=mem[read_addr];end
endmodule
