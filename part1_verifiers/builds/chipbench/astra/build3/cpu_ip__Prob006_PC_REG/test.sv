`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg [5:0] stall = '0;
reg flush = '0;
reg [31:0] new_pc = '0;
reg branch_flag_i = '0;
reg [31:0] branch_target_address_i = '0;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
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
RefModule  ref_model (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule  dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (pc_dut !== pc_ref) bad=1;
if (ce_dut !== ce_ref) bad=1;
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
 checking=0; rst=1; tick; tick; checking=1; check; rst=0;
 end
endtask


initial begin
 
 reset_dut;
 repeat(5) tick;
for(i=0;i<64;i=i+1) for(j=0;j<4;j=j+1) begin
stall=i;{flush,branch_flag_i}=j;new_pc=32'hfffffffc+i;branch_target_address_i=rnd();tick;
end
repeat(500) begin stall=rnd();flush=rnd()%5==0;branch_flag_i=rnd();new_pc=rnd();branch_target_address_i=rnd();tick;end
rst=1;repeat(3) tick;rst=0;repeat(4) tick;
flush=1;new_pc=32'hfffffffc;tick;flush=0;stall=0;branch_flag_i=0;repeat(4) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
