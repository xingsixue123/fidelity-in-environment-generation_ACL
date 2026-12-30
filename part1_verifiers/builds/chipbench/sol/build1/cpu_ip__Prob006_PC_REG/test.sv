`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst;
reg  flush;
reg  branch_flag_i;
reg [5:0] stall;
reg [31:0] new_pc;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire  ce_ref, ce_dut;
RefModule ref_inst(.clk(clk),.rst(rst),.flush(flush),.branch_flag_i(branch_flag_i),.stall(stall),.new_pc(new_pc),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule dut_inst(.clk(clk),.rst(rst),.flush(flush),.branch_flag_i(branch_flag_i),.stall(stall),.new_pc(new_pc),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({pc_ref,ce_ref} !== {pc_dut,ce_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{pc_ref,ce_ref},{pc_dut,ce_dut}); end end
end
integer step;
initial begin
 rst=1;
 flush=0;
 branch_flag_i=0;
 stall=0;
 new_pc=0;
 branch_target_address_i=0;
 #17;
 rst=0;
 for(step=0;step<1200;step=step+1) begin
 @(negedge clk);
 rst=($urandom_range(0,149)==0)?1:0;
 flush=$urandom;
 branch_flag_i=$urandom;
 stall=$urandom;
 new_pc=$urandom;
 branch_target_address_i=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
