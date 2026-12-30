`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst=0;
reg [5:0] stall=0;
reg flush=0;
reg [31:0] new_pc=0;
reg branch_flag_i=0;
reg [31:0] branch_target_address_i=0;
wire [31:0] pc_ref,pc_dut;
wire ce_ref,ce_dut;
RefModule oracle(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
reg pc_check=0;always @(posedge clk) begin if(!rst)pc_check<=1;else pc_check<=!ce_ref;end
task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if(ce_dut!==ce_ref)bad=1;if(pc_check && pc_dut!==pc_ref)bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{pc_ref,ce_ref},{pc_dut,ce_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst=1;#1;check;tick;tick;#2;rst=0;#1;check;end endtask
 task pulse_reset;begin #2;rst=1;#1;check;rst=0;#1;check;end endtask
always @(posedge clk)begin #0.1;checking=1;end
initial begin
rst=0;#1;reset_all;
for(i=0;i<64;i=i+1)begin stall=i;flush=(i%3==0);new_pc=32'hfffffffc;branch_flag_i=1;branch_target_address_i=i*12345;tick;end
 stall=0;flush=1;new_pc=32'hfffffffc;tick;flush=0;branch_flag_i=0;repeat(5)tick;
 for(i=0;i<1800;i=i+1)begin stall=rng();flush=(rng()%7==0);new_pc=rng();branch_flag_i=rng();branch_target_address_i=rng();tick;if(i%181==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
