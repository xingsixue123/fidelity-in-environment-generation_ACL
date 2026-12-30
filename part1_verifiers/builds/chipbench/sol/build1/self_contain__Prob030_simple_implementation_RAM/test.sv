`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  read_en;
reg  write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({read_data_ref} !== {read_data_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{read_data_ref},{read_data_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 read_en=0;
 write_en=0;
 read_addr=0;
 write_addr=0;
 write_data=0;
 #17;
 rst_n=1;
 for(step=0;step<1600;step=step+1) begin
 @(negedge clk);
 rst_n=1;
 read_en=$urandom;
 write_en=$urandom;
 read_addr=$urandom_range(0,7);
 write_addr=$urandom_range(0,7);
 write_data=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
