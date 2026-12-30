`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg rst=0;
reg [31:0] excepttype_i=0;
reg [31:0] cp0_epc_i=0;
reg stallreq_from_if=0;
reg stallreq_from_id=0;
reg stallreq_from_ex=0;
reg stallreq_from_mem=0;
wire [31:0] new_pc_ref,new_pc_dut;
wire flush_ref,flush_dut;
wire [5:0] stall_ref,stall_dut;
RefModule oracle(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if(flush_dut!==flush_ref || stall_dut!==stall_ref)bad=1;
 if(rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14) if(new_pc_dut!==new_pc_ref)bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{new_pc_ref,flush_ref,stall_ref},{new_pc_dut,flush_dut,stall_dut});end
 end end endtask
initial begin
#1;rst='1;excepttype_i='1;cp0_epc_i='1;stallreq_from_if='1;stallreq_from_id='1;stallreq_from_ex='1;stallreq_from_mem='1;#1;rst=0;excepttype_i=0;cp0_epc_i=0;stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;#1;checking=1;
for(i=0;i<2048;i=i+1) begin rst=(i>>4)&1;{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=i;
 case((i>>5)%8)0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;7:excepttype_i=32'h123;endcase cp0_epc_i=rng();#2;check;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
