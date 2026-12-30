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
reg rst=0;
reg [32-1:0] excepttype_i=0;
reg [32-1:0] cp0_epc_i=0;
reg stallreq_from_if=0;
reg stallreq_from_id=0;
reg stallreq_from_ex=0;
reg stallreq_from_mem=0;
wire [32-1:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [6-1:0] stall_ref, stall_dut;
RefModule  reference(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule  dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14) && ((^(new_pc_ref) === 1'bx) || (new_pc_dut !== new_pc_ref))) begin bad=1; if(errors<8) $display("t=%0t new_pc: got=%h expected=%h",$time,new_pc_dut,new_pc_ref); end
if((1) && ((^(flush_ref) === 1'bx) || (flush_dut !== flush_ref))) begin bad=1; if(errors<8) $display("t=%0t flush: got=%h expected=%h",$time,flush_dut,flush_ref); end
if((1) && ((^(stall_ref) === 1'bx) || (stall_dut !== stall_ref))) begin bad=1; if(errors<8) $display("t=%0t stall: got=%h expected=%h",$time,stall_dut,stall_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; rst='1; excepttype_i='1; cp0_epc_i='1; stallreq_from_if='1; stallreq_from_id='1; stallreq_from_ex='1; stallreq_from_mem='1; #1; rst=0; excepttype_i=0; cp0_epc_i=0; stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0; #1; 
for(i=0;i<32;i=i+1) for(j=0;j<16;j=j+1) begin
 rst=i[4]; excepttype_i=j; cp0_epc_i=rnd();
 {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=i; sample;
end
repeat(1000) begin rst=(rnd()%9==0); excepttype_i=rnd(); cp0_epc_i=rnd(); sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
