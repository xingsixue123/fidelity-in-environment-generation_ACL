`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg clk=0;
reg rst=0;
reg [6-1:0] stall=0;
reg flush=0;
reg [32-1:0] new_pc=0;
reg branch_flag_i=0;
reg [32-1:0] branch_target_address_i=0;
wire [32-1:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
RefModule  reference(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_ref),.ce(ce_ref));
TopModule  dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_dut),.ce(ce_dut));
integer reset_edges=0; always @(posedge clk) if(rst) reset_edges<=reset_edges+1; else reset_edges<=0;
task check; reg bad; begin bad=0; samples=samples+1;
if((!rst || reset_edges>=2) && ((^(pc_ref) === 1'bx) || (pc_dut !== pc_ref))) begin bad=1; if(errors<8) $display("t=%0t pc: got=%h expected=%h",$time,pc_dut,pc_ref); end
if((1) && ((^(ce_ref) === 1'bx) || (ce_dut !== ce_ref))) begin bad=1; if(errors<8) $display("t=%0t ce: got=%h expected=%h",$time,ce_dut,ce_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst=1; #2; clk=1; #1; check; #2; clk=0; #1; tick; rst=0; #1; check; end endtask
initial begin
rst=0; #1;  reset_dut;
repeat(8) tick;
for(i=0;i<64;i=i+1) for(j=0;j<4;j=j+1) begin
 stall=i; {flush,branch_flag_i}=j; new_pc=rnd(); branch_target_address_i=rnd(); tick;
end
stall=0; flush=1; new_pc=32'hfffffffc; tick; flush=0; branch_flag_i=0; repeat(4) tick;
repeat(1000) begin stall=rnd(); flush=(rnd()%4==0); branch_flag_i=rnd(); new_pc=rnd(); branch_target_address_i=rnd(); tick; end
reset_dut; repeat(6) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
