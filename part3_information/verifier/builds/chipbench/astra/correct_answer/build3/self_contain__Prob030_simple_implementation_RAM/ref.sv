`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire read_en,
 input wire write_en,
 input wire [8-1:0] read_addr,
 input wire [8-1:0] write_addr,
 input wire [4-1:0] write_data,
 output logic [4-1:0] read_data
);

reg [3:0] memory[0:7]; integer k;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin read_data<=0; for(k=0;k<8;k=k+1) memory[k]<=0; end
 else begin
  if(write_en && write_addr<8) memory[write_addr]<=write_data;
  if(read_en && read_addr<8) read_data<=memory[read_addr];
 end

endmodule
