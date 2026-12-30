`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst=1;
reg [5:0] stall=0;
reg flush=0;
reg [31:0] new_pc=0;
reg branch_flag_i=0;
reg [31:0] branch_target_address_i=0;
wire [31:0] pc_r,pc_c;
wire ce_r,ce_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_r),.ce(ce_r));
TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_c),.ce(ce_c));
task check;begin samples=samples+1;if((pc_r !== pc_c) || (ce_r !== ce_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst=0;
testing=1;
for(i=0;i<400;i=i+1) begin
@(negedge clk);
stall=$urandom;
flush=$urandom;
new_pc=$urandom;
branch_flag_i=$urandom;
branch_target_address_i=$urandom;
if(i==200 || i==201) rst=1; else rst=0;
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
