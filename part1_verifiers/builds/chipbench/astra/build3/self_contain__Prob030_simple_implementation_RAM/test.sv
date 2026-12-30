`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg read_en = '0;
reg write_en = '0;
reg [7:0] read_addr = '0;
reg [7:0] write_addr = '0;
reg [3:0] write_data = '0;
wire [3:0] read_data_ref, read_data_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (read_data_dut !== read_data_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 rst_n=1; #1; rst_n=0; #1; checking=1; check;
 tick; tick; rst_n=1;
 end
endtask


initial begin
 
 reset_dut;
 read_en=1;for(i=0;i<8;i=i+1) begin read_addr=i;tick;end
write_en=1;for(i=0;i<8;i=i+1) begin write_addr=i;write_data=15-i;read_addr=i;tick;end
write_en=0;for(i=0;i<8;i=i+1) begin read_addr=i;tick;end
repeat(800) begin read_en=rnd();write_en=rnd();read_addr=rnd()%8;write_addr=rnd()%8;write_data=rnd();tick;end
// Reinitialize explicitly after reset: memory preservation on reset is unspecified.
write_en=0;read_en=0;reset_dut;
write_en=1;for(i=0;i<8;i=i+1) begin write_addr=i;write_data=i;tick;end
write_en=0;read_en=1;for(i=0;i<8;i=i+1) begin read_addr=i;tick;end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
