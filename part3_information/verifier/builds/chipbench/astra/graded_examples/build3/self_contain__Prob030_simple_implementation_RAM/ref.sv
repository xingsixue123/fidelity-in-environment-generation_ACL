`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [7:0] read_addr,
    input wire [7:0] write_addr,
    input wire [3:0] write_data,
    output logic [3:0] read_data
);
reg [3:0] memory[0:7];integer n;
initial for(n=0;n<8;n=n+1)memory[n]=0;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin for(n=0;n<8;n=n+1)memory[n]<=0;read_data<=0;end
 else begin
  if(write_en&&write_addr<8)memory[write_addr]<=write_data;
  if(read_en)read_data<=(read_addr<8)?memory[read_addr]:0;
 end
endmodule
