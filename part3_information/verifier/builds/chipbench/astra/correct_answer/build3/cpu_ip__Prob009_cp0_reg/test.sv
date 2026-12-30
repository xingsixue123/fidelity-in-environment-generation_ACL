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
reg we_i=0;
reg [5-1:0] waddr_i=0;
reg [5-1:0] raddr_i=0;
reg [32-1:0] data_i=0;
reg [32-1:0] excepttype_i=0;
reg [6-1:0] int_i=0;
reg [32-1:0] current_inst_addr_i=0;
reg is_in_delayslot_i=0;
wire [32-1:0] data_o_ref, data_o_dut;
wire [32-1:0] count_o_ref, count_o_dut;
wire [32-1:0] compare_o_ref, compare_o_dut;
wire [32-1:0] status_o_ref, status_o_dut;
wire [32-1:0] cause_o_ref, cause_o_dut;
wire [32-1:0] epc_o_ref, epc_o_dut;
wire [32-1:0] config_o_ref, config_o_dut;
wire [32-1:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
RefModule  reference(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule  dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((rst || raddr_i==9 || raddr_i==11 || raddr_i==12 || raddr_i==13 || raddr_i==14 || raddr_i==15 || raddr_i==16) && ((^(data_o_ref) === 1'bx) || (data_o_dut !== data_o_ref))) begin bad=1; if(errors<8) $display("t=%0t data_o: got=%h expected=%h",$time,data_o_dut,data_o_ref); end
if((1) && ((^(count_o_ref) === 1'bx) || (count_o_dut !== count_o_ref))) begin bad=1; if(errors<8) $display("t=%0t count_o: got=%h expected=%h",$time,count_o_dut,count_o_ref); end
if((1) && ((^(compare_o_ref) === 1'bx) || (compare_o_dut !== compare_o_ref))) begin bad=1; if(errors<8) $display("t=%0t compare_o: got=%h expected=%h",$time,compare_o_dut,compare_o_ref); end
if((1) && ((^(status_o_ref) === 1'bx) || (status_o_dut !== status_o_ref))) begin bad=1; if(errors<8) $display("t=%0t status_o: got=%h expected=%h",$time,status_o_dut,status_o_ref); end
if((1) && ((^(cause_o_ref) === 1'bx) || (cause_o_dut !== cause_o_ref))) begin bad=1; if(errors<8) $display("t=%0t cause_o: got=%h expected=%h",$time,cause_o_dut,cause_o_ref); end
if((1) && ((^(epc_o_ref) === 1'bx) || (epc_o_dut !== epc_o_ref))) begin bad=1; if(errors<8) $display("t=%0t epc_o: got=%h expected=%h",$time,epc_o_dut,epc_o_ref); end
if((1) && ((^(config_o_ref) === 1'bx) || (config_o_dut !== config_o_ref))) begin bad=1; if(errors<8) $display("t=%0t config_o: got=%h expected=%h",$time,config_o_dut,config_o_ref); end
if((1) && ((^(prid_o_ref) === 1'bx) || (prid_o_dut !== prid_o_ref))) begin bad=1; if(errors<8) $display("t=%0t prid_o: got=%h expected=%h",$time,prid_o_dut,prid_o_ref); end
if((1) && ((^(timer_int_o_ref) === 1'bx) || (timer_int_o_dut !== timer_int_o_ref))) begin bad=1; if(errors<8) $display("t=%0t timer_int_o: got=%h expected=%h",$time,timer_int_o_dut,timer_int_o_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst=1; #2; clk=1; #1; check; #2; clk=0; #1; tick; rst=0; #1; check; end endtask
initial begin
rst=0; #1;  reset_dut;
for(i=0;i<32;i=i+1) begin raddr_i=i; tick; end
// Program short timer intervals, compare clearing, and count wrap.
we_i=1; waddr_i=9; data_i=0; tick;
waddr_i=11; data_i=5; tick; we_i=0; repeat(10) tick;
we_i=1; waddr_i=11; data_i=0; tick; we_i=0; repeat(5) tick;
we_i=1; waddr_i=9; data_i=32'hfffffffc; tick; we_i=0; repeat(8) tick;
for(i=0;i<32;i=i+1) begin we_i=1; waddr_i=i; data_i=32'hffffffff; tick; we_i=0; raddr_i=i; tick; end
for(i=0;i<16;i=i+1) for(j=0;j<2;j=j+1) begin
 excepttype_i=14; tick; excepttype_i=i; is_in_delayslot_i=j; current_inst_addr_i=rnd(); tick;
 current_inst_addr_i=rnd(); is_in_delayslot_i=!j; tick;
end
repeat(3500) begin
 we_i=rnd()%3==0; waddr_i=9+rnd()%8; raddr_i=9+rnd()%8;
 data_i=rnd(); int_i=rnd(); current_inst_addr_i=rnd(); is_in_delayslot_i=rnd();
 excepttype_i=(rnd()%4==0)?(rnd()%16):0; tick;
end
reset_dut; we_i=0; excepttype_i=0; repeat(10) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
