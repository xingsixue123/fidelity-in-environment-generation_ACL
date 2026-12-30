`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [7:0] read_addr,
    input wire [7:0] write_addr,
    input wire [3:0] write_data,
    output logic [3:0] read_data);
reg [3:0] memory [0:7];
integer k;
initial for(k=0;k<8;k=k+1) memory[k]=0;
always @(posedge clk) if(rst_n && write_en && write_addr<8) memory[write_addr]<=write_data;
always @(posedge clk or negedge rst_n)
 if(!rst_n) read_data<=0;
 else if(read_en) read_data<=memory[read_addr];
endmodule
